import sys
from pathlib import Path
from parser import MapParser, MapParsingError


def run_parser_on_file(file_path: str) -> None:
    path = Path(file_path)
    if not path.exists():
        print(f"❌ Error: File '{file_path}' does not exist.")
        return

    print(f"\n--- Parsing: {path.name} ---")
    parser = MapParser(file_path)

    try:
        # Assuming your parser has a parse_file or parse method
        parser.parse()

        print("✅ Parsing Successful!\n")
        print(f"Start Zone : {parser._start_zone}")
        print(f"End Zone   : {parser._end_zone}")
        print(f"Zones ({len(parser._parsed_zones)}):")
        for zone_name, zone in parser._parsed_zones.items():
            print(f"  • {zone_name}: type={zone.zone_type.name}, "
                  f"max_drones={zone.max_drones}, color={zone.color}")

        print(f"\nConnections ({len(parser._parsed_connections)}):")
        for conn in parser._parsed_connections:
            print(f"  • {conn.zone1} <-> {conn.zone2} "
                  f"(max_capacity={conn.max_link_capacity})")

    except MapParsingError as e:
        print(f"❌ Parsing Error Detected: {e}")
    except Exception as e:
        print(f"💥 Unexpected Error: {e}")


def main():
    # Option A: Test against a list of test map files in a folder
    test_folder = Path("test_maps")

    if test_folder.exists() and test_folder.is_dir():
        map_files = list(test_folder.glob("*.txt"))
        if map_files:
            for map_file in map_files:
                run_parser_on_file(str(map_file))
            return

    # Option B: Run a specific file passed via command line,
    # or fall back to default
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
    else:
        target_file = "sample_map.txt"
        # Replace with one of your existing test files

    run_parser_on_file(target_file)


if __name__ == "__main__":
    main()
