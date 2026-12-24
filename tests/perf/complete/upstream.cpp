// Upstream's half of the autocomplete benchmark: see main.blood, which does and prints the same.
#include "Luau/Ast.h"
#include "Luau/AstQuery.h"
#include "Luau/Autocomplete.h"
#include "Luau/BuiltinDefinitions.h"
#include "Luau/Common.h"
#include "Luau/ConfigResolver.h"
#include "Luau/Error.h"
#include "Luau/Flags.h"
#include "Luau/FragmentAutocomplete.h"
#include "Luau/Frontend.h"
#include "Luau/ToString.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <time.h>
#include <unistd.h>

#include <linux/perf_event.h>
#include <sys/resource.h>
#include <sys/syscall.h>

using namespace Luau;

static const char* kEdits[] = {"a", ".", ":", "(", " ", "\""};

struct Files : FileResolver
{
    std::optional<SourceCode> readSource(const ModuleName& name) override
    {
        FILE* f = fopen(name.c_str(), "rb");
        if (!f)
            return std::nullopt;
        std::string text;
        char buffer[65536];
        while (size_t n = fread(buffer, 1, sizeof(buffer), f))
            text.append(buffer, n);
        fclose(f);
        return SourceCode{text, SourceCode::Module};
    }

    std::optional<ModuleInfo> resolveModule(const ModuleInfo* context, AstExpr* node, const TypeCheckLimits& limits) override
    {
        AstExprConstantString* expr = node->as<AstExprConstantString>();
        if (!expr || !context)
            return std::nullopt;
        std::string path(expr->value.data, expr->value.size);
        if (path.compare(0, 2, "./") != 0)
            return std::nullopt;
        size_t slash = context->name.rfind('/');
        return ModuleInfo{(slash == std::string::npos ? "." : context->name.substr(0, slash)) + "/" + path.substr(2) + ".luau"};
    }
};

struct Counters
{
    int fd = -1;

    static int open(uint64_t config, int group)
    {
        perf_event_attr a;
        memset(&a, 0, sizeof(a));
        a.type = PERF_TYPE_HARDWARE;
        a.size = sizeof(a);
        a.config = config;
        a.exclude_kernel = 1;
        a.exclude_hv = 1;
        a.read_format = PERF_FORMAT_GROUP;
        return int(syscall(SYS_perf_event_open, &a, 0, -1, group, 0));
    }

    Counters()
    {
        fd = open(PERF_COUNT_HW_INSTRUCTIONS, -1);
        if (fd >= 0)
            open(PERF_COUNT_HW_CPU_CYCLES, fd);
    }

    struct Sample
    {
        uint64_t instructions = 0, cycles = 0, ns = 0;
    };

    Sample read()
    {
        Sample s;
        uint64_t values[3] = {};
        if (fd >= 0 && ::read(fd, values, sizeof(values)) > 0)
        {
            s.instructions = values[1];
            s.cycles = values[2];
        }
        timespec t;
        clock_gettime(CLOCK_MONOTONIC, &t);
        s.ns = t.tv_sec * 1000000000ull + t.tv_nsec;
        return s;
    }
};

// What reading the counters itself takes: the least of many tries.
static Counters::Sample overhead(Counters& counters)
{
    Counters::Sample least;
    least.instructions = least.cycles = ~0ull;
    for (int i = 0; i < 200; ++i)
    {
        Counters::Sample before = counters.read(), after = counters.read();
        least.instructions = std::min(least.instructions, after.instructions - before.instructions);
        least.cycles = std::min(least.cycles, after.cycles - before.cycles);
    }
    return least;
}

static uint64_t without(uint64_t used, uint64_t nothing)
{
    return used > nothing ? used - nothing : 0;
}

static long residentKib()
{
    long pages = 0, resident = 0;
    if (FILE* f = fopen("/proc/self/statm", "r"))
    {
        if (fscanf(f, "%ld %ld", &pages, &resident) != 2)
            resident = 0;
        fclose(f);
    }
    return resident * (getpagesize() / 1024);
}

static size_t sizeOfAnswer(const AutocompleteResult& result)
{
    size_t n = result.entryMap.size();
    for (const auto& [name, entry] : result.entryMap)
        n += name.size();
    return n;
}

static std::optional<AutocompleteEntryMap> nothing(std::string, std::optional<const ExternType*>, std::optional<std::string>)
{
    return std::nullopt;
}

static size_t answer(Frontend& frontend, const std::string& request, const FrontendOptions& options, const std::string& name, const std::string& text, Position position)
{
    if (request == "plain")
        return sizeOfAnswer(autocomplete(frontend, name, position, nothing));
    if (request == "fragment")
    {
        ParseOptions parse;
        parse.captureComments = true;
        Allocator allocator;
        AstNameTable names{allocator};
        ParseResult parsed = Parser::parse(text.c_str(), text.size(), names, allocator, parse);
        FragmentContext context{text, parsed, options, std::nullopt};
        FragmentAutocompleteStatusResult result = tryFragmentAutocomplete(frontend, name, position, context, nothing);
        return result.result ? sizeOfAnswer(result.result->acResults) : 0;
    }
    ModulePtr module = (options.forAutocomplete ? frontend.moduleResolverForAutocomplete : frontend.moduleResolver).getModule(name);
    const SourceModule* source = frontend.getSourceModule(name);
    if (!module || !source)
        return 0;
    std::optional<TypeId> type = findTypeAtPosition(*module, *source, position);
    return type ? toString(*type).size() : 0;
}

int main(int argc, char** argv)
{
    setLuauFlagsDefault();
    SolverMode solver = SolverMode::New;
    Mode mode = Mode::Nonstrict;
    std::string request = "plain", name;
    size_t positions = 300, repeat = 1;
    bool quiet = false;
    int atLine = -1, atColumn = -1;
    for (int i = 1; i < argc; ++i)
    {
        std::string arg = argv[i];
        if (arg == "plain" || arg == "fragment" || arg == "hover")
            request = arg;
        else if (arg == "--solver=old")
            solver = SolverMode::Old;
        else if (arg == "--mode=strict")
            mode = Mode::Strict;
        else if (arg.compare(0, 12, "--positions=") == 0)
            positions = atoi(argv[i] + 12);
        else if (arg.compare(0, 9, "--repeat=") == 0)
            repeat = atoi(argv[i] + 9);
        else if (arg == "--quiet")
            quiet = true;
        else if (arg.compare(0, 5, "--at=") == 0)
            sscanf(argv[i] + 5, "%d,%d", &atLine, &atColumn);
        else
            name = arg;
    }

    Files files;
    NullConfigResolver configs;
    configs.defaultConfig.mode = mode;
    FrontendOptions options;
    options.retainFullTypeGraphs = true;
    options.forAutocomplete = solver == SolverMode::Old;
    Frontend frontend(solver, &files, &configs, options);
    registerBuiltinGlobals(frontend, frontend.globals);
    freeze(frontend.globals.globalTypes);
    if (solver == SolverMode::Old)
    {
        registerBuiltinGlobals(frontend, frontend.globalsForAutocomplete, true);
        freeze(frontend.globalsForAutocomplete.globalTypes);
    }

    std::optional<SourceCode> code = files.readSource(name);
    if (!code)
        return 1;
    const std::string& text = code->source;
    Counters counters;
    Counters::Sample before = counters.read();
    frontend.check(name, options);
    Counters::Sample after = counters.read();
    std::string out = "check " + std::to_string(after.instructions - before.instructions) + " " + std::to_string(after.cycles - before.cycles) + " " +
                      std::to_string(after.ns - before.ns) + " " + std::to_string(residentKib()) + "\n";
    Counters::Sample nothing = overhead(counters);
    size_t step = std::max<size_t>(10, text.size() / positions);
    int line = 0, column = 0, k = 0;
    for (size_t i = 0; i <= text.size(); ++i)
    {
        if (atLine >= 0 ? line == atLine && column == atColumn : i % step == 0)
        {
            Position cursor(line, column);
            std::string fresh;
            if (request == "fragment")
            {
                fresh = text.substr(0, i) + kEdits[k % 6] + text.substr(i);
                cursor.column += 1;
            }
            ++k;
            for (size_t r = 0; r < repeat; ++r)
            {
                if (!quiet)
                    before = counters.read();
                size_t size = 0;
                try
                {
                    size = answer(frontend, request, options, name, fresh, cursor);
                }
                catch (const InternalCompilerError&)
                {
                }
                if (quiet)
                    continue;
                after = counters.read();
                out += std::to_string(line) + "," + std::to_string(column) + " " + std::to_string(without(after.instructions - before.instructions, nothing.instructions)) + " " +
                       std::to_string(without(after.cycles - before.cycles, nothing.cycles)) + " " + std::to_string(after.ns - before.ns) + " " + std::to_string(size) + "\n";
            }
        }
        if (i < text.size() && text[i] == '\n')
            ++line, column = 0;
        else
            ++column;
    }
    rusage usage;
    getrusage(RUSAGE_SELF, &usage);
    out += "memory " + std::to_string(residentKib()) + " " + std::to_string(usage.ru_maxrss) + "\n";
    fwrite(out.data(), 1, out.size(), stdout);
    return 0;
}
