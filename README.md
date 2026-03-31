# 🔍 s3recon

> **Discover the AWS account ID that owns any S3 bucket — fast.**

[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Author](https://img.shields.io/badge/author-Anubhav%20Dhakal-purple.svg)](https://github.com/Experience-rookie)

`s3recon` is a cloud penetration testing tool that discovers the **AWS account ID** of any S3 bucket owner — even completely private ones. This is useful during cloud red team engagements when you encounter S3 buckets and need to identify what AWS account they belong to, which lets you then enumerate SNS topics, Lambda functions, or other resources in that account.

Built while solving the **Wiz Cloud Security Championship Challenge 10 — "Happy Birthday S3"**.

---

## 📖 How It Works

AWS IAM has a condition key called `s3:ResourceAccount` that allows you to restrict S3 access to buckets owned by specific accounts. It supports wildcards (`*`).

`s3recon` abuses this by:

1. Taking a role you control that has `s3:GetObject` or `s3:ListBucket` on the target bucket
2. Re-assuming that same role with an **inline session policy** that restricts access to accounts matching `"0*"`
3. If access is **allowed** → the account ID starts with `0`
4. If access is **denied** → try `1`, `2`, ... until allowed
5. Repeating for all 12 digits, building the account ID one digit at a time

```
Position 1: test 0* → denied, 1* → denied, ... 3* → ALLOWED → first digit = 3
Position 2: test 30* → denied, 37* → ALLOWED → second digit = 7
...
Position 12: → 370540381921  ✓
```

This technique was originally documented by the [Cloudar team](https://cloudar.be/awsblog/finding-the-account-id-of-any-public-s3-bucket/) and implemented in [s3-account-search](https://github.com/WeAreCloudar/s3-account-search). `s3recon` is an enhanced version with parallel discovery, better UX, and a clean package structure.

---

## 🚀 Installation

### From PyPI (recommended)
```bash
pip install s3recon
# or
pipx install s3recon
```

### From Source
```bash
git clone https://github.com/Experience-rookie/s3recon
cd s3recon
pip install -e .
```

### Direct (no install)
```bash
git clone https://github.com/Experience-rookie/s3recon
cd s3recon
pip install -r requirements.txt
python3 -m s3recon.cli --help
```

---

## 📋 Prerequisites

### 1. AWS Credentials
You need any valid AWS credentials — even a free-tier personal account works. Set them up via:

```bash
aws configure
# or
export AWS_ACCESS_KEY_ID="..."
export AWS_SECRET_ACCESS_KEY="..."
```

### 2. An IAM Role with S3 Access to the Target Bucket

The role needs **at least one** of:
- `s3:GetObject` on the target bucket
- `s3:ListBucket` on the target bucket

Create one in your AWS account:

```bash
# Create the role
aws iam create-role \
  --role-name s3recon \
  --assume-role-policy-document '{
    "Version":"2012-10-17",
    "Statement":[{
      "Effect":"Allow",
      "Principal":{"AWS":"arn:aws:iam::YOUR_ACCOUNT_ID:user/YOUR_USER"},
      "Action":"sts:AssumeRole"
    }]
  }'

# Attach S3 read policy
aws iam attach-role-policy \
  --role-name s3recon \
  --policy-arn arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess
```

> **Why does this work on private buckets?**
> The `s3:ResourceAccount` condition is evaluated by IAM, not by the bucket's resource policy. So even if the bucket itself denies your access, the *pattern matching* on account ID still reveals whether you'd be allowed *if* the bucket were in that account.
> 
> For truly private buckets with no public access, you need a role that legitimately has access (e.g., from the same CTF challenge environment, or a pre-existing trust relationship).

---

## 💻 Usage

```bash
s3recon --role ROLE_ARN --bucket BUCKET [options]
```

### Arguments

| Flag | Short | Description |
|------|-------|-------------|
| `--role` | `-r` | **Required.** IAM role ARN with S3 access to the target |
| `--bucket` | `-b` | **Required.** Target bucket (see format examples below) |
| `--profile` | `-p` | AWS CLI profile to use (default: current environment) |
| `--threads` | `-t` | Parallel threads for digit testing — max 5 recommended (default: 1) |
| `--output` | `-o` | Save discovered account ID to a file |
| `--no-banner` | | Suppress banner (useful for scripting) |

### Bucket Format

```bash
my-bucket                    # bucket only
my-bucket/path/to/file.txt   # bucket + object key (more reliable)
s3://my-bucket               # s3:// prefix accepted
s3://my-bucket/app.js        # s3:// with object key
```

---

## 📚 Examples

### Basic — bucket only
```bash
s3recon \
  --role arn:aws:iam::485370341081:role/s3recon \
  --bucket my-target-bucket
```

### With a known object key (faster & more reliable)
```bash
s3recon \
  --role arn:aws:iam::485370341081:role/s3recon \
  --bucket my-target-bucket/index.html
```

### Parallel mode (~5x faster)
```bash
s3recon \
  --role arn:aws:iam::485370341081:role/s3recon \
  --bucket my-target-bucket/app.js \
  --threads 5
```

### Use a named AWS profile
```bash
s3recon \
  --role arn:aws:iam::485370341081:role/s3recon \
  --bucket my-target-bucket \
  --profile pentester
```

### Save output to file
```bash
s3recon \
  --role arn:aws:iam::485370341081:role/s3recon \
  --bucket my-target-bucket \
  --output account.txt
```

### Use in scripts (no banner, pipe output)
```bash
ACCOUNT=$(s3recon --no-banner \
  --role arn:aws:iam::485370341081:role/s3recon \
  --bucket my-target-bucket \
  --output /dev/stdout 2>/dev/null)

echo "Found account: $ACCOUNT"
```

---

## 🖥️ Sample Output

```
 ____  _____                      
/ ___||___ / _ __ ___  ___ ___  _ __  
\___ \  |_ \| '__/ _ \/ __/ _ \| '_ \ 
 ___) |___) | | |  __/ (_| (_) | | | |
|____/|____/|_|  \___|\___\___/|_| |_|

  AWS S3 Bucket Account ID Discovery Tool
  ─────────────────────────────────────────────
  Author  │ Anubhav Dhakal
  GitHub  │ https://github.com/Experience-rookie/s3recon
  Version │ 1.0.0
  ─────────────────────────────────────────────

───────────────────────────────────────────────────────
[*] Target  : s3://my-target-bucket/app.js
[*] Role    : arn:aws:iam::485370341081:role/s3recon
[*] Profile : default (env)
[*] Threads : 1
───────────────────────────────────────────────────────

[*] Verifying role access to target bucket...
[*] Starting account ID brute-force (12 digits)...

  [01/12] Found digit → 3  Account so far: 3???????????  (1.2s)
  [02/12] Found digit → 7  Account so far: 37??????????  (2.4s)
  [03/12] Found digit → 0  Account so far: 370?????????  (3.1s)
  ...
  [12/12] Found digit → 1  Account so far: 370540381921  (14.3s)

═══════════════════════════════════════════════════════
[!!!] ACCOUNT ID FOUND: 370540381921
═══════════════════════════════════════════════════════

[+] Bucket s3://my-target-bucket is owned by account: 370540381921
[+] Total time: 14.3s

[*] Next steps:
  • SNS topic: arn:aws:sns:<region>:370540381921:<topic-name>
  • Lambda:    arn:aws:lambda:<region>:370540381921:function:<name>
  • S3 bucket: arn:aws:s3:::my-target-bucket
```

---

## 🔗 Real-World Attack Chain Example

This tool was critical in solving the **Wiz Cloud Security Championship Challenge 10**. Here's how it fit into the full attack chain:

```
1. Recon          → Found S3 bucket: wiz-birthday-s3-party (hosts website)
2. s3recon        → Discovered infrastructure account ID: 370540381921
3. SNS Subscribe  → Cross-account subscribe to BirthdayPartyInvites topic
                    (endpoint bypass: ?x=user@company.com satisfies StringLike condition)
4. Token Capture  → Received invitation token via SNS notification webhook
5. API Bypass     → Content-Type: text/plain bypasses API Gateway schema validation
6. Path Traversal → os.path.join("templates", "/flag") = "/flag.txt" (absolute path injection)
7. Flag           → Private file read from S3, rendered as birthday card URL
```

---

## ⚠️ Legal Disclaimer

This tool is intended for **authorized security testing only**.

- Only use on AWS accounts and S3 buckets you own or have explicit written permission to test
- The authors are not responsible for any misuse or damage caused by this tool
- Always comply with AWS Terms of Service and applicable laws

---

## 🤝 Contributing

Pull requests are welcome! Ideas for improvement:

- [ ] Binary search mode (test multiple digits per position simultaneously)
- [ ] Auto-create the IAM role if it doesn't exist
- [ ] JSON/CSV output format
- [ ] Integration with other AWS resource enumeration tools
- [ ] Docker image

```bash
git clone https://github.com/Experience-rookie/s3recon
cd s3recon
pip install -e ".[dev]"
```

---

## 📜 Credits

- Original technique by [Cloudar](https://cloudar.be/awsblog/finding-the-account-id-of-any-public-s3-bucket/)
- Inspired by [s3-account-search](https://github.com/WeAreCloudar/s3-account-search) by WeAreCloudar
- Built while solving [Wiz Cloud Security Championship](https://cloudsecuritychampionship.com) Challenge 10

---

## 📄 License

MIT — see [LICENSE](LICENSE)
