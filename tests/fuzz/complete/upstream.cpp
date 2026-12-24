// Upstream's half of the autocomplete comparison: see main.blood, which has to print the same.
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
#include <set>
#include <string>
#include <vector>

using namespace Luau;

struct Files : FileResolver
{
    std::map<std::string, std::string> sources;

    std::optional<SourceCode> readSource(const ModuleName& name) override
    {
        auto it = sources.find(name);
        if (it == sources.end())
            return std::nullopt;
        return SourceCode{it->second, SourceCode::Module};
    }
};

static const char* kEdits[] = {"", ".", ":", " a", "(", "\"", "\n", "local z = ", " :: ", "end"};

// Names with several bindings in one scope. Which of them is suggested depends on addresses (Scope::bindings is an
// unordered_map), so main.blood and this program leave out what they say about it, and what is suggested because of its type.
static void addDuplicates(const Module* module, std::set<std::string>& names)
{
    if (!module)
        return;
    for (const auto& [location, scope] : module->scopes)
    {
        std::set<std::string> seen;
        for (const auto& [symbol, binding] : scope->bindings)
            if (!seen.insert(toString(symbol)).second)
                names.insert(toString(symbol));
    }
}

/// A long type is cut short where the names of its cycles happen to end, so allow for more.
static std::string printed(TypeId ty)
{
    ToStringOptions opts;
    opts.maxTypeLength = 100000;
    return toString(ty, opts);
}

static void print(std::string& out, const AutocompleteResult& result, const std::vector<std::string>& calls, const std::set<std::string>& duplicates)
{
    out += "context " + std::to_string(int(result.context)) + "\n";
    std::vector<std::string> lines = calls;
    for (const auto& [name, e] : result.entryMap)
    {
        if (e.kind == AutocompleteEntryKind::Binding && duplicates.count(name))
        {
            lines.push_back(name + " several");
            continue;
        }
        std::string line = name + " " + std::to_string(int(e.kind)) + " " + (duplicates.empty() ? std::to_string(int(e.typeCorrect)) : "?") + " " + (e.deprecated ? "D" : "-") + (e.wrongIndexType ? "W" : "-") +
                           (e.indexedWithSelf ? "S" : "-") + (e.replaceDotWithColon ? "R" : "-") + " " + std::to_string(int(e.parens));
        line += " " + (e.type ? printed(*e.type) : std::string("-"));
        line += " " + (e.containingExternType && *e.containingExternType ? (*e.containingExternType)->name : std::string("-"));
        line += " " + e.documentationSymbol.value_or("-") + " " + e.insertText.value_or("-");
        for (const std::string& tag : e.tags)
            line += " #" + tag;
        for (char& c : line)
            if (c == '\n')
                c = ' ';
        lines.push_back(line);
    }
    std::sort(lines.begin(), lines.end());
    for (const std::string& line : lines)
        out += "  " + line + "\n";
}

int main(int argc, char** argv)
{
    setLuauFlagsDefault();
    SolverMode solver = SolverMode::New;
    Mode mode = Mode::Nonstrict;
    bool fragment = false;
    int most = 100;
    std::vector<std::string> names;
    Files files;
    for (int i = 1; i < argc; ++i)
    {
        if (strcmp(argv[i], "--solver=old") == 0)
            solver = SolverMode::Old;
        else if (strcmp(argv[i], "--mode=strict") == 0)
            mode = Mode::Strict;
        else if (strcmp(argv[i], "--fragment") == 0)
            fragment = true;
        else if (strncmp(argv[i], "--positions=", 12) == 0)
            most = atoi(argv[i] + 12);
        else if (argv[i][0] != '-')
        {
            names.push_back(argv[i]);
            std::string text;
            if (FILE* f = fopen(argv[i], "rb"))
            {
                char buffer[4096];
                while (size_t n = fread(buffer, 1, sizeof(buffer), f))
                    text.append(buffer, n);
                fclose(f);
            }
            files.sources[argv[i]] = text;
        }
    }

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

    for (const std::string& name : names)
    {
        const std::string& text = files.sources[name];
        printf("file %s\n", name.c_str());
        try
        {
            frontend.check(name, options);
        }
        catch (const InternalCompilerError& e)
        {
            printf("check: %s\n", e.what());
            continue;
        }
        std::set<std::string> duplicates;
        ModulePtr checked = (solver == SolverMode::Old ? frontend.moduleResolverForAutocomplete : frontend.moduleResolver).getModule(name);
        addDuplicates(checked.get(), duplicates);
        // every position up to the last one, or as many as were asked for, evenly spread
        size_t step = std::max<size_t>(1, text.size() / most);
        unsigned line = 0, column = 0;
        std::string last;
        for (size_t i = 0; i <= text.size(); ++i)
        {
            if (i % step == 0)
            {
                std::vector<std::string> calls;
                auto callback = [&](std::string tag, std::optional<const ExternType*> context, std::optional<std::string> contents) -> std::optional<AutocompleteEntryMap>
                {
                    calls.push_back("call " + tag + " " + (context && *context ? (*context)->name : std::string("-")) + " " + contents.value_or("-"));
                    return std::nullopt;
                };
                std::string out;
                try
                {
                    if (fragment)
                    {
                        std::string edit = kEdits[(i / step) % (sizeof(kEdits) / sizeof(kEdits[0]))];
                        std::string fresh = text.substr(0, i) + edit + text.substr(i);
                        Position cursor{line, column + unsigned(edit.size())};
                        if (edit == "\n")
                            cursor = {line + 1, 0};
                        ParseOptions parse;
                        parse.captureComments = true;
                        Allocator allocator;
                        AstNameTable table{allocator};
                        ParseResult parsed = Parser::parse(fresh.c_str(), fresh.size(), table, allocator, parse);
                        FragmentContext full{fresh, parsed, options, std::nullopt};
                        FragmentAutocompleteStatusResult result = tryFragmentAutocomplete(frontend, name, cursor, full, callback);
                        out = "status " + std::to_string(int(result.status)) + "\n";
                        if (result.result)
                        {
                            std::set<std::string> both = duplicates;
                            addDuplicates(result.result->incrementalModule.get(), both);
                            print(out, result.result->acResults, calls, both);
                        }
                    }
                    else
                        print(out, autocomplete(frontend, name, Position{line, column}, callback), calls, duplicates);
                }
                catch (const InternalCompilerError& e)
                {
                    out = std::string("error ") + e.what() + "\n";
                }
                printf("at %u,%u\n", line, column);
                if (out == last)
                    printf("  same\n");
                else
                    fwrite(out.data(), 1, out.size(), stdout);
                last = out;
            }
            if (i < text.size() && text[i] == '\n')
                ++line, column = 0;
            else
                ++column;
        }
    }
    return 0;
}
