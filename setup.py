from setuptools import setup, find_packages

setup(
    name="scaling-engine",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "psycopg2-binary",
        "pydantic",
        "pydantic-settings",
        "redis",
        "numpy",
        "scikit-learn",
        "pandas",
        "prometheus-client",
        "httpx",
        "requests",
        "rich",
        "typer",
        "python-dotenv",
        "pyyaml",
        "psutil",
    ],
)