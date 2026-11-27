import argparse


class ArgParse:
    def __init__(self):
        parser = argparse.ArgumentParser(
            prog="eiga-cli",
            description="Browse, stream and download localized movies."
        )

        # latest command
        parser.add_argument(
            "command",
            nargs="?",
            choices=["list-latest", "list-localized"],
            help="Show latest or localized movies"
        )

        # localized search flag
        parser.add_argument(
            "--localized",
            action="store_true",
            help="Search movie in localized lists"
        )

        # search
        parser.add_argument(
            "-s", "--search",
            nargs="+",
            metavar="MOVIE",
            help="Search movie"
        )

        # year
        parser.add_argument(
            "-y", "--year",
            type=str,
            metavar="YEAR",
            help="Movie year"
        )

        # play/download
        group = parser.add_mutually_exclusive_group()

        group.add_argument(
            "-p", "--play",
            action="store_true",
            help="Stream movie"
        )

        group.add_argument(
            "-d", "--download",
            action="store_true",
            help="Download movie (default)"
        )

        self.parser = parser

    def parse(self):
        args = self.parser.parse_args()
        if args.command and args.search:
            self.parser.error("Choose a command or --search, not both.")
        if args.year and not args.search:
            self.parser.error("--year requires --search.")
        if args.localized and not args.search:
            self.parser.error("--localized requires --search.")
        if not args.command and not args.search:
            self.parser.error("Enter --search MOVIE, list-latest, or list-localized.")

        self.query = " ".join(args.search) if args.search else None
        self.year = args.year
        self.isdubsearch = args.localized
        self.latest = args.command == "list-latest"
        self.localized = args.command == "list-localized"

        # Download is the default
        self.download = not args.play

        return self
