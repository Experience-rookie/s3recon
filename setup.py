from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

with open("requirements.txt") as f:
    requirements = f.read().splitlines()

setup(
    name="s3recon",
    version="1.0.0",
    author="Anubhav Dhakal",
    description="Discover the AWS account ID that owns any S3 bucket",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/Experience-rookie/s3recon",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "s3recon=s3recon.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Security",
        "Intended Audience :: Information Technology",
    ],
    keywords="aws s3 security pentest cloud recon account-id",
)
