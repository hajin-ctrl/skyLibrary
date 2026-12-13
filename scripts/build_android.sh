#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../android"
# Install Gradle 8.9 and JDK 17; wrapper is not bundled until generated from official distribution.
gradle --version | grep -Eq '^Gradle 8\.9$' || { echo 'Gradle 8.9 required'; exit 1; }
gradle --no-daemon assembleDebug
