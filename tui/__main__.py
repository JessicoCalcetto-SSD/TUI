import os

from tui.app import App
from tui.client import ApiClient


def main(name: str) -> None:
    if name == "__main__":
        base_url = os.getenv("JESSICO_API_URL", "http://localhost:8000/api")
        App(ApiClient(base_url=base_url)).run()


main(__name__)
