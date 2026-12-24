#!/bin/sh
# Writes analysis/builtin_image_data.blood: the builtin types as the type checker reads them at startup. Run it when the test
# "the image has the builtins that registering them gives" fails, which it does after a change to the definitions in
# analysis/embedded_builtin_definitions.blood, to how they are registered, or to a struct that the type store keeps.
# On a merge conflict in that file take either side, and run this.
set -eu
cd "$(dirname "$0")/.."
tools/build.sh builtin-image
build/builtin-image >build/builtin_image_data.blood
mv build/builtin_image_data.blood analysis/builtin_image_data.blood
