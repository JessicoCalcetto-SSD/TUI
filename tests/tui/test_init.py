import importlib
import sys

import typeguard
from typeguard import CollectionCheckStrategy

import tui


def test_tui_init_configures_typeguard_all_items_and_import_hook():
    importlib.reload(tui)
    assert typeguard.config.collection_check_strategy == CollectionCheckStrategy.ALL_ITEMS
    assert any(
        "typeguard" in type(finder).__module__ and "tui" in getattr(finder, "packages", ())
        for finder in sys.meta_path
    )
