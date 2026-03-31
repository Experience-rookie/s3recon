#!/usr/bin/env python3
"""
s3recon - AWS S3 Bucket Account ID Discovery Tool

Author  : Anubhav Dhakal
GitHub  : https://github.com/Experience-rookie/s3recon
License : MIT

Finds the AWS account ID that owns any S3 bucket using the
s3:ResourceAccount IAM policy condition with wildcard brute-force.
"""

import json
import time
from botocore.exceptions import ClientError
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional
import boto3


def build_restriction_policy(prefix: str) -> dict:
    """
    Build an inline session policy that restricts S3 access
    to buckets owned by accounts matching the given prefix wildcard.
    Uses the s3:ResourceAccount condition key.
    """
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "s3:GetObject",
                    "s3:ListBucket",
                    "s3:HeadObject",
                    "s3:HeadBucket"
                ],
                "Resource": "*",
                "Condition": {
                    "StringLike": {
                        "s3:ResourceAccount": f"{prefix}*"
                    }
                }
            }
        ]
    }


def assume_role_with_policy(sts_client, role_arn: str, policy: dict, session_name: str) -> dict:
    """Assume a role with an additional inline session policy."""
    response = sts_client.assume_role(
        RoleArn=role_arn,
        RoleSessionName=session_name,
        Policy=json.dumps(policy),
        DurationSeconds=900
    )
    return response["Credentials"]


def make_s3_client(credentials: dict):
    """Create a boto3 S3 client from temporary credentials."""
    return boto3.client(
        "s3",
        aws_access_key_id=credentials["AccessKeyId"],
        aws_secret_access_key=credentials["SecretAccessKey"],
        aws_session_token=credentials["SessionToken"],
    )


def can_access(s3_client, bucket: str, key: Optional[str] = None) -> bool:
    """
    Check whether the S3 client can access the given bucket/object.
    Returns True if allowed (even 404 = allowed but not found).
    Returns False if denied (403).
    """
    try:
        if key:
            s3_client.head_object(Bucket=bucket, Key=key)
        else:
            s3_client.head_bucket(Bucket=bucket)
        return True
    except ClientError as e:
        status = e.response["ResponseMetadata"]["HTTPStatusCode"]
        code = e.response["Error"]["Code"]
        # 404/NoSuchKey = access allowed, object just doesn't exist
        if status == 404 or code in ("404", "NoSuchKey", "NoSuchBucket"):
            return True
        # 403 = policy denied us
        return False
    except Exception:
        return False


def verify_base_access(sts_client, role_arn: str, bucket: str, key: Optional[str]) -> bool:
    """Verify the role can access the target before we begin brute-forcing."""
    try:
        creds = assume_role_with_policy(
            sts_client, role_arn,
            build_restriction_policy(""),   # empty prefix = no restriction
            "s3recon-verify"
        )
        s3 = make_s3_client(creds)
        return can_access(s3, bucket, key)
    except ClientError:
        return False


def test_digit(sts_client, role_arn: str, bucket: str, key: Optional[str],
               prefix: str, digit: str, position: int) -> tuple[str, bool]:
    """Test a single digit at the given position. Returns (digit, allowed)."""
    test_prefix = prefix + digit
    policy = build_restriction_policy(test_prefix)
    try:
        creds = assume_role_with_policy(
            sts_client, role_arn, policy,
            f"s3recon-p{position}-d{digit}-{int(time.time())}"
        )
        s3 = make_s3_client(creds)
        return digit, can_access(s3, bucket, key)
    except Exception:
        return digit, False


def find_digit(sts_client, role_arn: str, bucket: str, key: Optional[str],
               prefix: str, position: int, threads: int = 1) -> Optional[str]:
    """Find the correct digit at a given position, sequentially or in parallel."""
    if threads <= 1:
        for digit in "0123456789":
            _, allowed = test_digit(sts_client, role_arn, bucket, key, prefix, digit, position)
            if allowed:
                return digit
        return None

    # Parallel mode
    results = {}
    with ThreadPoolExecutor(max_workers=threads) as executor:
        futures = {
            executor.submit(test_digit, sts_client, role_arn, bucket, key, prefix, d, position): d
            for d in "0123456789"
        }
        for future in as_completed(futures):
            digit, allowed = future.result()
            if allowed:
                results[digit] = True

    for digit in "0123456789":
        if results.get(digit):
            return digit
    return None


def discover_account_id(role_arn: str, bucket: str, key: Optional[str],
                         profile: Optional[str], threads: int,
                         progress_callback=None) -> Optional[str]:
    """
    Core logic: brute-force the 12-digit AWS account ID one digit at a time.

    Args:
        role_arn: IAM role ARN with S3 access to target bucket
        bucket: Target S3 bucket name
        key: Optional object key within bucket
        profile: AWS CLI profile name
        threads: Parallel threads for digit testing
        progress_callback: Optional callable(position, digit, prefix, elapsed)

    Returns:
        12-digit account ID string, or None on failure
    """
    session = boto3.Session(profile_name=profile) if profile else boto3.Session()
    sts_client = session.client("sts")

    if not verify_base_access(sts_client, role_arn, bucket, key):
        return None

    prefix = ""
    start = time.time()

    for position in range(12):
        digit = find_digit(sts_client, role_arn, bucket, key, prefix, position, threads)
        if digit is None:
            return None
        prefix += digit
        if progress_callback:
            progress_callback(position, digit, prefix, time.time() - start)

    return prefix


def parse_bucket_path(path: str) -> tuple[str, Optional[str]]:
    """
    Parse various bucket path formats into (bucket, key).

    Accepts:
        my-bucket
        my-bucket/path/to/file.txt
        s3://my-bucket
        s3://my-bucket/path/to/file.txt
    """
    path = path.replace("s3://", "").rstrip("/")
    if "/" in path:
        bucket, key = path.split("/", 1)
        return bucket, key or None
    return path, None
