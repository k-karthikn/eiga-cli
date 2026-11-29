import argparse

from src.version import EMBEDDED_PLAYER_VERSION


class ArgParse:
    def __init__(self):
        parser = argparse.ArgumentParser(
            prog="eiga-cli",
            description="Browse, stream and download localized, English and redacted-source movies and series."
        )

        parser.add_argument(
            "--player-version",
            action="version",
            version=f"eiga-player {EMBEDDED_PLAYER_VERSION}",
            help="Show the version of the embedded eiga-player"
        )

        # provider selection
        parser.add_argument(
            "--localized",
            action="store_true",
            help="Use the localized source (redacted-source; both sources with --localized)"
        )

        parser.add_argument(
            "--english",
            action="store_true",
            help="Use the redacted-source English movie catalogue (requires --search)"
        )

        parser.add_argument(
            "--redacted-source",
            action="store_true",
            help="Use the redacted-source movie and series magnet catalogue (requires --search)"
        )

        parser.add_argument(
            "--localized",
            action="store_true",
            help="Search both redacted-source and redacted-source localized catalogues (requires --search)"
        )

        parser.add_argument(
            "--latest",
            action="store_true",
            help="Show latest redacted-source releases"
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
        if not args.localized and not args.english and not args.redacted-source:
            self.parser.error("Choose a source with --localized, --english or --redacted-source (add --localized with --localized for redacted-source).")
        if args.redacted-source and args.localized:
            self.parser.error("--redacted-source cannot be combined with --localized.")
        if args.redacted-source and args.english:
            self.parser.error("--redacted-source cannot be combined with --english.")
        if args.redacted-source and args.localized:
            self.parser.error("--redacted-source cannot be combined with --localized.")
        if args.redacted-source and args.latest:
            self.parser.error("--redacted-source --latest is not supported yet.")
        if args.english and args.localized:
            self.parser.error("--english cannot be combined with --localized.")
        if args.english and args.localized:
            self.parser.error("--english cannot be combined with --localized.")
        if args.english and args.latest:
            self.parser.error("--english --latest is not supported yet.")
        if args.localized and args.latest:
            self.parser.error("--localized --localized --latest is not supported yet.")
        if args.latest and (args.search or args.year):
            self.parser.error("--latest cannot be combined with --search or --year.")
        if args.year and not args.search:
            self.parser.error("--year requires --search.")
        if args.english and not args.search:
            self.parser.error("--english requires --search.")
        if args.localized and not args.search:
            self.parser.error("--localized requires --search.")
        if args.redacted-source and not args.search:
            self.parser.error("--redacted-source requires --search.")
        if not args.search and not args.latest:
            self.parser.error("Enter --localized/--english/--redacted-source --search MOVIE or --localized --latest.")

        self.query = " ".join(args.search) if args.search else None
        self.year = args.year
        self.latest = args.latest
        self.localized = args.localized
        self.localized = args.localized
        self.english = args.english
        self.redacted-source = args.redacted-source

        # Download is the default
        self.download = not args.play

        return self
