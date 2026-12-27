set -eu

cd "$(dirname "$0")"
find src/gui -name '*.blp' -exec sh -ec '
    for blueprint do
        blueprint-compiler compile --output "${blueprint%.blp}.ui" "$blueprint"
    done
' sh {} +
