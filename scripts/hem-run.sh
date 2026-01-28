#!/usr/bin/env bash
# Home Energy Model (HEM) - Easy runner script
# Usage: ./scripts/hem-run.sh <input_file.json> <weather_file.epw> [options]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BINARY_PATH="$PROJECT_DIR/target/release/hem"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

show_usage() {
    echo "Home Energy Model (HEM) - Building Energy Simulation"
    echo ""
    echo "Usage: $0 <input_file.json> <weather_file.epw> [options]"
    echo ""
    echo "Required Arguments:"
    echo "  input_file.json     Path to HEM input JSON file"
    echo "  weather_file.epw    Path to weather data file in EPW format"
    echo ""
    echo "Options:"
    echo "  --fhs               Use Future Homes Standard assumptions"
    echo "  --fhs-fee           Use FHS Fabric Energy Efficiency assumptions"
    echo "  --fhs-compliance    Run FHS compliance calculation"
    echo "  --heat-balance      Output heat balance for each zone"
    echo "  --detailed          Output detailed heating/cooling information"
    echo "  --preprocess        Run preprocessing step only"
    echo "  --tariff FILE       Path to tariff data file (CSV)"
    echo "  --help              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 input.json weather.epw"
    echo "  $0 input.json weather.epw --fhs"
    echo "  $0 input.json weather.epw --detailed --heat-balance"
    echo ""
    echo "Output:"
    echo "  Results are written to <input_file>__results/ directory"
}

# Check for help flag
for arg in "$@"; do
    if [[ "$arg" == "--help" || "$arg" == "-h" ]]; then
        show_usage
        exit 0
    fi
done

# Require at least 2 arguments
if [[ $# -lt 2 ]]; then
    echo -e "${RED}Error: Missing required arguments${NC}"
    echo ""
    show_usage
    exit 1
fi

INPUT_FILE="$1"
WEATHER_FILE="$2"
shift 2

# Validate input file
if [[ ! -f "$INPUT_FILE" ]]; then
    echo -e "${RED}Error: Input file not found: $INPUT_FILE${NC}"
    exit 1
fi

# Validate weather file
if [[ ! -f "$WEATHER_FILE" ]]; then
    echo -e "${RED}Error: Weather file not found: $WEATHER_FILE${NC}"
    exit 1
fi

# Build binary if not present
if [[ ! -f "$BINARY_PATH" ]]; then
    echo -e "${YELLOW}Building HEM release binary...${NC}"
    cd "$PROJECT_DIR"
    cargo build --release --features cli
    echo -e "${GREEN}Build complete${NC}"
fi

# Map script options to hem options
HEM_OPTS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --fhs)
            HEM_OPTS+=("--future-homes-standard")
            shift
            ;;
        --fhs-fee)
            HEM_OPTS+=("--future-homes-standard-FEE")
            shift
            ;;
        --fhs-compliance)
            HEM_OPTS+=("--fhs-compliance")
            shift
            ;;
        --heat-balance)
            HEM_OPTS+=("--heat-balance")
            shift
            ;;
        --detailed)
            HEM_OPTS+=("--detailed-output-heating-cooling")
            shift
            ;;
        --preprocess)
            HEM_OPTS+=("--preprocess-only")
            shift
            ;;
        --tariff)
            if [[ -n "$2" ]]; then
                HEM_OPTS+=("--tariff-file" "$2")
                shift 2
            else
                echo -e "${RED}Error: --tariff requires a file path${NC}"
                exit 1
            fi
            ;;
        *)
            # Pass through any other options
            HEM_OPTS+=("$1")
            shift
            ;;
    esac
done

# Run HEM
echo -e "${GREEN}Running Home Energy Model...${NC}"
echo "  Input: $INPUT_FILE"
echo "  Weather: $WEATHER_FILE"
if [[ ${#HEM_OPTS[@]} -gt 0 ]]; then
    echo "  Options: ${HEM_OPTS[*]}"
fi
echo ""

"$BINARY_PATH" "$INPUT_FILE" -e "$WEATHER_FILE" "${HEM_OPTS[@]}"

echo ""
echo -e "${GREEN}Simulation complete!${NC}"
