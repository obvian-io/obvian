from setuptools import setup, find_packages

setup(
    name="obvian",
    version="0.1.0",
    description="AI agent orchestration using Petri nets",
    author="Rishabh Pathak",
    author_email="rishabh.pathaknr@gmail.com",
    url="https://github.com/obvian-io/obvian",
    license="MIT",
    python_requires=">=3.9",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    extras_require={
        "dev": ["pytest", "pytest-asyncio"],
    },
)
