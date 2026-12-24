// Upstream's half of the editing benchmark: see main.blood, which does and prints the same.
#include "Luau/BuiltinDefinitions.h"
#include "Luau/Common.h"
#include "Luau/ConfigResolver.h"
#include "Luau/Flags.h"
#include "Luau/Frontend.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>
#include <time.h>
#include <unistd.h>
#include <vector>

#include <linux/perf_event.h>
#include <sys/syscall.h>

using namespace Luau;

struct Files : FileResolver
{
    std::string folder;

    std::optional<SourceCode> readSource(const ModuleName& name) override
    {
        FILE* f = fopen((folder + "/" + name + ".luau").c_str(), "rb");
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
        if (!expr || !context || expr->value.size == 0 || expr->value.data[0] != '.')
            return std::nullopt;
        std::filesystem::path parent = std::filesystem::path(context->name).parent_path();
        return ModuleInfo{(parent / std::string(expr->value.data, expr->value.size)).lexically_normal().generic_string()};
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

static Counters::Sample before;

static void end(Counters& counters, const char* what, size_t result)
{
    Counters::Sample now = counters.read();
    printf("%s %llu %llu %llu %zu\n", what, (unsigned long long)(now.instructions - before.instructions),
        (unsigned long long)(now.cycles - before.cycles), (unsigned long long)(now.ns - before.ns), result);
}

int main(int argc, char** argv)
{
    setLuauFlagsDefault();
    SolverMode solver = SolverMode::New;
    bool retain = true;
    size_t rounds = 40, count = 5;
    Files files;
    files.folder = ".";
    for (int i = 1; i < argc; i++)
    {
        std::string arg = argv[i];
        if (arg == "--solver=old")
            solver = SolverMode::Old;
        else if (arg == "--forget")
            retain = false;
        else if (arg.compare(0, 9, "--rounds=") == 0)
            rounds = size_t(atoi(arg.c_str() + 9));
        else if (arg.compare(0, 8, "--files=") == 0)
            count = size_t(std::max(atoi(arg.c_str() + 8), 1));
        else
            files.folder = arg;
    }
    FrontendOptions options;
    options.retainFullTypeGraphs = retain;
    options.runLintChecks = true;
    NullConfigResolver config;
    Frontend frontend(solver, &files, &config, options);
    registerBuiltinGlobals(frontend, frontend.globals);
    freeze(frontend.globals.globalTypes);

    std::vector<std::string> names;
    for (const auto& entry : std::filesystem::recursive_directory_iterator(files.folder))
        if (entry.path().extension() == ".luau")
            names.push_back(std::filesystem::relative(entry.path(), files.folder).replace_extension().generic_string());
    std::sort(names.begin(), names.end());

    Counters counters;
    before = counters.read();
    for (const std::string& name : names)
        frontend.queueModuleCheck(name);
    size_t checked = frontend.checkQueuedModules(options).size();
    end(counters, "first", checked);
    printf("memory %ld\n", residentKib());
    for (size_t round = 0; round < rounds; round++)
    {
        const std::string& name = names[(round % count) * names.size() / count + names.size() / (2 * count)];
        std::vector<ModuleName> marked;
        before = counters.read();
        frontend.markDirty(name, &marked);
        end(counters, "mark", marked.size());
        before = counters.read();
        size_t errors = frontend.check(name, options).errors.size();
        end(counters, "check", errors);
        before = counters.read();
        errors = frontend.check(name, options).errors.size();
        end(counters, "same", errors);
    }
    for (const std::string& name : names)
        frontend.check(name, options);
    size_t found = 0;
    before = counters.read();
    for (const std::string& name : names)
        found += frontend.check(name, options).errors.size();
    end(counters, "sames", found);
    found = 0;
    before = counters.read();
    for (const std::string& name : names)
    {
        std::vector<ModuleName> marked;
        frontend.markDirty(name, &marked);
        found += marked.size();
    }
    end(counters, "marks", found);
    printf("memory %ld\n", residentKib());
}
