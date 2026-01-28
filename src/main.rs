extern crate hem;

use clap::{Args, Parser};
use hem::output::FileOutput;
use hem::read_weather_file::{weather_data_to_vec, ExternalConditions};
use hem::{run_project, ProjectFlags, HEM_VERSION};
use std::ffi::OsStr;
use std::fs;
use std::fs::File;
use std::io::BufReader;
use std::path::{Path, PathBuf};
use tracing::debug;
use tracing_subscriber::fmt::format::FmtSpan;

const ABOUT: &str = "Home Energy Model (HEM) - Building Energy Performance Simulation

HEM is a high-performance building energy simulation engine that calculates
annual energy consumption and carbon emissions for residential buildings.

It models:
  - Building physics (heat loss, thermal mass, ventilation)
  - Heating and cooling systems (heat pumps, boilers, etc.)
  - Hot water systems and distribution
  - On-site generation (PV, batteries)
  - Energy supply and tariffs

Output files are written to: <input_file>__results/";

const LONG_ABOUT: &str = "Home Energy Model (HEM) - Building Energy Performance Simulation

HEM is a high-performance building energy simulation engine written in Rust,
implementing the Home Energy Model for calculating energy performance of
residential buildings.

BASIC USAGE:
    hem input.json -e weather.epw

EXAMPLES:
    # Basic simulation
    hem my_building.json -e london_weather.epw

    # With Future Homes Standard assumptions
    hem my_building.json -e weather.epw --future-homes-standard

    # With detailed heating/cooling output
    hem my_building.json -e weather.epw --detailed-output-heating-cooling

    # With tariff data for cost calculations
    hem my_building.json -e weather.epw -t tariff_data.csv

OUTPUT:
    Results are written to: <input_file>__results/
    - results.csv: Timestep-by-timestep energy data
    - results_summary.csv: Annual summary statistics
    - results_static.csv: Static building parameters

For more information, visit: https://github.com/communitiesuk/epb-home-energy-model";

#[derive(Parser, Default, Debug)]
#[clap(
    name = "hem",
    author = "Department for Levelling Up, Housing and Communities",
    version = HEM_VERSION,
    about = ABOUT,
    long_about = LONG_ABOUT
)]
struct SapArgs {
    /// Path to the HEM input JSON file describing the building and systems
    #[arg(value_name = "INPUT_FILE")]
    input_file: String,
    #[command(flatten)]
    weather_file: WeatherFileType,
    /// Path to energy tariff data file in CSV format (for cost calculations)
    #[arg(long, short, value_name = "FILE")]
    tariff_file: Option<String>,
    /// Run preprocessing step only and output preprocessed JSON
    #[arg(long, short, default_value_t = false)]
    preprocess_only: bool,
    #[command(flatten)]
    #[cfg(feature = "fhs")]
    wrapper_choice: WrapperChoice,
    /// Output detailed heat balance for each thermal zone
    #[clap(long, default_value_t = false)]
    heat_balance: bool,
    /// Enable verbose logging of tracing spans (for debugging)
    #[clap(long, default_value_t = false)]
    log_spans: bool,
    /// Output detailed timestep information for heating and cooling systems
    #[clap(long, default_value_t = false)]
    detailed_output_heating_cooling: bool,
}

#[derive(Args, Clone, Copy, Default, Debug)]
#[group(required = false, multiple = false)]
#[cfg(feature = "fhs")]
struct WrapperChoice {
    #[arg(long, help = "Use Future Homes Standard calculation assumptions")]
    future_homes_standard: bool,
    #[arg(
        long = "future-homes-standard-FEE",
        help = "Use Future Homes Standard Fabric Energy Efficiency assumptions"
    )]
    future_homes_standard_fee: bool,
    #[arg(
        long = "future-homes-standard-notA",
        help = "Use Future Homes Standard calculation assumptions for notional option A"
    )]
    future_homes_standard_not_a: bool,
    #[arg(
        long = "future-homes-standard-notB",
        help = "Use Future Homes Standard calculation assumptions for notional option B"
    )]
    future_homes_standard_not_b: bool,
    #[arg(
        long = "future-homes-standard-FEE-notA",
        help = "Use Future Homes Standard Fabric Energy Efficiency assumptions for notional option A"
    )]
    future_homes_standard_fee_not_a: bool,
    #[arg(
        long = "future-homes-standard-FEE-notB",
        help = "Use Future Homes Standard Fabric Energy Efficiency assumptions for notional option B"
    )]
    future_homes_standard_fee_not_b: bool,
    #[arg(
        long = "fhs-compliance",
        help = "Run an FHS compliance calculation. This overrides all other FHS related flags"
    )]
    fhs_compliance: bool,
}

#[derive(Args, Clone, Default, Debug)]
#[group(required = false, multiple = false)]
struct WeatherFileType {
    /// Path to weather file in EnergyPlus Weather (EPW) format
    #[arg(long, short = 'e', value_name = "FILE")]
    epw_file: Option<String>,
    /// Path to CIBSE weather file in CSV format (alternative to EPW)
    #[arg(long = "CIBSE-weather-file", short = 'C', value_name = "FILE")]
    cibse_weather_file: Option<String>,
}

fn main() -> anyhow::Result<()> {
    let args = SapArgs::parse();

    // set up basic tracing
    let tracing_subscriber = {
        let mut builder = tracing_subscriber::fmt::fmt().with_max_level(tracing::Level::TRACE);

        if args.log_spans {
            builder = builder.with_span_events(FmtSpan::CLOSE);
        }

        builder.finish()
    };
    tracing::subscriber::set_global_default(tracing_subscriber)
        .expect("setting tracing subscriber failed");

    let input_file = args.input_file.as_str();
    let input_file_ext = Path::new(input_file).extension().and_then(OsStr::to_str);
    let input_file_stem = match input_file_ext {
        Some(ext) => &input_file[..(input_file.len() - ext.len() - 1)],
        None => input_file,
    };
    let input_file_stem = PathBuf::from(input_file_stem);

    let mut output_path = PathBuf::new();
    output_path.push(format!("{}__results", input_file_stem.to_str().unwrap()));
    fs::create_dir_all(&output_path)?;
    let input_file_name = input_file_stem.file_name().unwrap().to_str().unwrap();
    // following is rough initial mapping given existing fhs options
    let output_type = output_type_from_wrapper_choice(&args.wrapper_choice);
    let file_output = FileOutput::new(
        output_path,
        format!("{input_file_name}__{output_type}__{{}}.{{}}"),
    );

    let external_conditions: Option<ExternalConditions> = match args.weather_file {
        WeatherFileType {
            epw_file: Some(ref file),
            cibse_weather_file: None,
        } => {
            let external_conditions_data = weather_data_to_vec(File::open(file)?);
            match external_conditions_data {
                Ok(data) => Some(data),
                Err(_) => panic!("Could not parse the weather file!"),
            }
        }
        WeatherFileType {
            epw_file: None,
            cibse_weather_file: Some(_),
        } => None,
        _ => None,
    };

    let project_flags = (&args).into();

    let response = run_project(
        BufReader::new(File::open(Path::new(input_file))?),
        file_output,
        external_conditions,
        args.tariff_file.as_ref().map(|f| f.as_str()),
        &project_flags,
    )?;

    if let Some(response) = response {
        debug!(
            "JSON response: {}",
            serde_json::to_string_pretty(&response)?
        );
    }

    Ok(())
}

fn output_type_from_wrapper_choice(wrapper_choice: &WrapperChoice) -> &str {
    if wrapper_choice.future_homes_standard {
        "FHS"
    } else if wrapper_choice.future_homes_standard_fee {
        "FHS_FEE"
    } else if wrapper_choice.future_homes_standard_not_a {
        "FHS_notA"
    } else if wrapper_choice.future_homes_standard_not_b {
        "FHS_notB"
    } else if wrapper_choice.future_homes_standard_fee_not_a {
        "FHS_FEE_notA"
    } else if wrapper_choice.future_homes_standard_fee_not_b {
        "FHS_FEE_notB"
    } else {
        "core"
    }
}

impl From<&SapArgs> for ProjectFlags {
    fn from(args: &SapArgs) -> Self {
        let mut flags = ProjectFlags::empty();
        if args.preprocess_only {
            flags.insert(ProjectFlags::PRE_PROCESS_ONLY);
        }
        if args.heat_balance {
            flags.insert(ProjectFlags::HEAT_BALANCE);
        }
        if args.detailed_output_heating_cooling {
            flags.insert(ProjectFlags::DETAILED_OUTPUT_HEATING_COOLING);
        }
        #[cfg(feature = "fhs")]
        {
            let fhs = args.wrapper_choice;
            if fhs.future_homes_standard {
                flags.insert(ProjectFlags::FHS_ASSUMPTIONS);
            }
            if fhs.future_homes_standard_fee {
                flags.insert(ProjectFlags::FHS_FEE_ASSUMPTIONS);
            }
            if fhs.future_homes_standard_not_a {
                flags.insert(ProjectFlags::FHS_NOT_A_ASSUMPTIONS);
            }
            if fhs.future_homes_standard_not_b {
                flags.insert(ProjectFlags::FHS_NOT_B_ASSUMPTIONS);
            }
            if fhs.future_homes_standard_fee_not_a {
                flags.insert(ProjectFlags::FHS_FEE_NOT_A_ASSUMPTIONS)
            }
            if fhs.future_homes_standard_fee_not_b {
                flags.insert(ProjectFlags::FHS_FEE_NOT_B_ASSUMPTIONS)
            }
            if fhs.fhs_compliance {
                flags.insert(ProjectFlags::FHS_COMPLIANCE);
            }
        }

        flags
    }
}
