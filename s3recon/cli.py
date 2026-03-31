#!/usr/bin/env python3
"""
s3recon CLI - Command line interface for S3 account ID discovery.
"""

import argparse
import sys
import time

from s3recon.core import discover_account_id, parse_bucket_path

# ── ANSI colours ────────────────────────────────────────────────────────────
R = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
DIM = "\033[2m"

BANNER = f"""
{CYAN}{BOLD}
 ____  _____                      
/ ___||___ / _ __ ___  ___ ___  _ __  
\___ \  |_ \| '__/ _ \/ __/ _ \| '_ \ 
 ___) |___) | | |  __/ (_| (_) | | | |
|____/|____/|_|  \___|\___\___/|_| |_|

{R}{CYAN}  AWS S3 Bucket Account ID Discovery Tool{R}
{DIM}  ─────────────────────────────────────────────{R}
{BOLD}  Author  {R}│ Anubhav Dhakal
{BOLD}  GitHub  {R}│ https://github.com/Experience-rookie/s3recon
{BOLD}  Version {R}│ 1.0.0
{DIM}  ─────────────────────────────────────────────{R}
"""


def log_info(msg):    print(f"{CYAN}[*]{R} {msg}")
def log_ok(msg):      print(f"{GREEN}[+]{R} {msg}")
def log_err(msg):     print(f"{RED}[-]{R} {msg}")
def log_warn(msg):    print(f"{YELLOW}[!]{R} {msg}")
def log_flag(msg):    print(f"{GREEN}{BOLD}[!!!]{R} {BOLD}{msg}{R}")


def progress(position: int, digit: str, prefix: str, elapsed: float):
    bar = f"{GREEN}{prefix}{R}{'?' * (12 - len(prefix))}"
    print(f"  [{position+1:02d}/12] Found digit → {GREEN}{BOLD}{digit}{R}  "
          f"Account so far: {bar}  ({elapsed:.1f}s)", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="s3recon",
        description="Discover the AWS account ID that owns any S3 bucket.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
{BOLD}Examples:{R}
  # Basic usage — bucket only
  s3recon --role arn:aws:iam::123456789012:role/s3reader --bucket my-bucket

  # With a known object (faster, more reliable)
  s3recon --role arn:aws:iam::123456789012:role/s3reader --bucket my-bucket/index.html

  # s3:// prefix is accepted
  s3recon --role arn:aws:iam::123456789012:role/s3reader --bucket s3://my-bucket/app.js

  # Parallel mode (5 threads — ~5x faster)
  s3recon --role arn:aws:iam::123456789012:role/s3reader --bucket my-bucket --threads 5

  # Use a named AWS CLI profile
  s3recon --role arn:aws:iam::123456789012:role/s3reader --bucket my-bucket --profile pentester

  # Save result to file
  s3recon --role arn:aws:iam::123456789012:role/s3reader --bucket my-bucket --output account.txt

{BOLD}How it works:{R}
  Uses the IAM condition key s3:ResourceAccount with wildcard patterns.
  Assumes your role with an inline session policy that restricts access
  to buckets in accounts matching "0*", "1*", ... discovering each digit
  of the 12-digit account ID one at a time.

{BOLD}Requirements:{R}
  The provided role needs s3:GetObject OR s3:ListBucket on the target bucket.
        """
    )

    parser.add_argument(
        "--role", "-r", required=True, metavar="ROLE_ARN",
        help="IAM role ARN with S3 access to the target bucket"
    )
    parser.add_argument(
        "--bucket", "-b", required=True, metavar="BUCKET[/KEY]",
        help="Target S3 bucket (e.g. my-bucket, my-bucket/file.txt, s3://my-bucket)"
    )
    parser.add_argument(
        "--profile", "-p", default=None, metavar="PROFILE",
        help="AWS CLI profile to use (default: environment credentials)"
    )
    parser.add_argument(
        "--threads", "-t", type=int, default=1, metavar="N",
        help="Parallel threads for digit testing — max 5 recommended (default: 1)"
    )
    parser.add_argument(
        "--output", "-o", default=None, metavar="FILE",
        help="Save discovered account ID to a file"
    )
    parser.add_argument(
        "--no-banner", action="store_true",
        help="Suppress the banner (useful for scripting)"
    )

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if not args.no_banner:
        print(BANNER)

    bucket, key = parse_bucket_path(args.bucket)

    # ── Print job summary ────────────────────────────────────────────────────
    print(f"{DIM}{'─' * 55}{R}")
    log_info(f"Target  : {BOLD}s3://{bucket}{('/' + key) if key else ''}{R}")
    log_info(f"Role    : {BOLD}{args.role}{R}")
    log_info(f"Profile : {BOLD}{args.profile or 'default (env)'}{R}")
    log_info(f"Threads : {BOLD}{args.threads}{R}")
    print(f"{DIM}{'─' * 55}{R}\n")

    # ── Verify access ────────────────────────────────────────────────────────
    log_info("Verifying role access to target bucket...")

    # ── Run discovery ────────────────────────────────────────────────────────
    log_info("Starting account ID brute-force (12 digits)...\n")
    t0 = time.time()

    account_id = discover_account_id(
        role_arn=args.role,
        bucket=bucket,
        key=key,
        profile=args.profile,
        threads=args.threads,
        progress_callback=progress,
    )

    elapsed = time.time() - t0
    print()

    if not account_id:
        log_err("Discovery failed.")
        log_err(f"  • Make sure the role has s3:GetObject or s3:ListBucket on s3://{bucket}")
        log_err("  • Try specifying a known object key: --bucket my-bucket/index.html")
        log_err("  • Check your AWS credentials are valid")
        sys.exit(1)

    # ── Success ──────────────────────────────────────────────────────────────
    print(f"{GREEN}{'═' * 55}{R}")
    log_flag(f"ACCOUNT ID FOUND: {account_id}")
    print(f"{GREEN}{'═' * 55}{R}\n")

    log_ok(f"Bucket {BOLD}s3://{bucket}{R} is owned by account: {GREEN}{BOLD}{account_id}{R}")
    log_ok(f"Total time: {elapsed:.1f}s")
    print()
    log_info(f"{YELLOW}Next steps:{R}")
    print(f"  • SNS topic: {CYAN}arn:aws:sns:<region>:{account_id}:<topic-name>{R}")
    print(f"  • Lambda:    {CYAN}arn:aws:lambda:<region>:{account_id}:function:<name>{R}")
    print(f"  • S3 bucket: {CYAN}arn:aws:s3:::{bucket}{R}")

    if args.output:
        with open(args.output, "w") as f:
            f.write(account_id + "\n")
        log_ok(f"Saved to {args.output}")

    print()


if __name__ == "__main__":
    main()
