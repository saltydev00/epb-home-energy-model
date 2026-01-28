# Home Energy Model (HEM) Build Recipes
# To use these recipes you need to have just installed.
# You can do this using homebrew with `brew install just`.

# Default recipe - show available commands
default:
    @just --list

# Build the HEM CLI application in release mode
build:
    cargo build --release --features cli

# Build with all features enabled (including FHS)
build-all:
    cargo build --release --all-features

# Build in debug mode (faster compilation, slower execution)
build-debug:
    cargo build --features cli

# Install HEM CLI to ~/.cargo/bin
install:
    cargo install --path . --features cli

# Uninstall HEM CLI from ~/.cargo/bin
uninstall:
    cargo uninstall hem

# Run tests
test:
    cargo test --workspace --exclude hem-lambda

# Run tests with all features
test-all:
    cargo test --workspace --exclude hem-lambda --all-features

# Run the validator (requires epb-home-energy-model-output-validator repo)
validate:
    #!/usr/bin/env bash
    cd {{justfile_directory()}}/../epb-home-energy-model-output-validator && cargo run -- --rust-only && cargo test && cd {{justfile_directory()}}

# Run HEM with a demo file (requires weather file path)
run-demo weather_file:
    cargo run --release --features cli -- examples/input/core/demo.json -e {{weather_file}}

# Run HEM with a specific input file and weather file
run input_file weather_file:
    cargo run --release --features cli -- {{input_file}} -e {{weather_file}}

# Run HEM with FHS (Future Homes Standard) assumptions
run-fhs input_file weather_file:
    cargo run --release --features cli -- {{input_file}} -e {{weather_file}} --future-homes-standard

# Run HEM with detailed heating/cooling output
run-detailed input_file weather_file:
    cargo run --release --features cli -- {{input_file}} -e {{weather_file}} --detailed-output-heating-cooling

# Run HEM with heat balance output for zones
run-heat-balance input_file weather_file:
    cargo run --release --features cli -- {{input_file}} -e {{weather_file}} --heat-balance

# Run preprocessing only (outputs preprocessed JSON)
preprocess input_file weather_file:
    cargo run --release --features cli -- {{input_file}} -e {{weather_file}} --preprocess-only

# Check code formatting
fmt-check:
    cargo fmt --check

# Format code
fmt:
    cargo fmt

# Run clippy lints
lint:
    cargo clippy --all-features -- -D warnings

# Clean build artifacts
clean:
    cargo clean

# Build AWS Lambda package (ARM64)
lambda-build:
    cargo lambda build --arm64 -r --package=hem-lambda

# Deploy AWS Lambda
lambda-deploy binary_name:
    cargo lambda deploy --binary-name {{binary_name}}

# Show help message
help:
    @echo "Home Energy Model (HEM) - Command Line Interface"
    @echo ""
    @echo "Build Commands:"
    @echo "  just build          - Build release binary"
    @echo "  just build-all      - Build with all features"
    @echo "  just install        - Install to ~/.cargo/bin"
    @echo ""
    @echo "Run Commands:"
    @echo "  just run <input.json> <weather.epw>  - Run simulation"
    @echo "  just run-demo <weather.epw>          - Run demo simulation"
    @echo "  just run-fhs <input.json> <weather.epw> - Run with FHS"
    @echo ""
    @echo "Test Commands:"
    @echo "  just test           - Run all tests"
    @echo "  just validate       - Run output validator"
    @echo ""
    @echo "For more info: just --list"
