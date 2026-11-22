#!/usr/bin/env bash
# Compiles the legacy Java code + LegacyProbe, runs it on a clean copy of
# legacy/data-sample, and saves the answers as the golden file that the new
# system's tests compare against.
#
# Needs: a JDK (javac + java) on the PATH. Works in Git Bash on Windows too.
set -euo pipefail

# work with relative paths so folders with spaces are safe
cd "$(dirname "$0")/.."
BUILD="legacy-harness/build"
WORK="legacy-harness/work"
GOLDEN="pos/tests/golden/legacy_golden.json"

rm -rf "$BUILD" "$WORK"
mkdir -p "$BUILD" "$WORK" "$(dirname "$GOLDEN")"

find legacy/src -name "*.java" > "$BUILD/sources.txt"
javac -nowarn -encoding UTF-8 -d "$BUILD" @"$BUILD/sources.txt"
javac -nowarn -encoding UTF-8 -cp "$BUILD" -d "$BUILD" legacy-harness/LegacyProbe.java

# headless = no windows pop up; stack traces from legacy go to stderr
java -Djava.awt.headless=true -Dfile.encoding=UTF-8 -cp "$BUILD" LegacyProbe \
     legacy/data-sample "$WORK" > "$GOLDEN"

echo "Golden file written to $GOLDEN"
