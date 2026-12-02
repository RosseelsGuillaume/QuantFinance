from pathlib import Path

import pytest

from hw_tree.curve import load_ecb_par_yields, load_eiopa
from hw_tree.tree import HullWhiteTree

DATA = Path(__file__).parents[1] / "data"
A, SIGMA = 0.03, 0.01


@pytest.fixture(scope="session")
def eiopa():
    return load_eiopa(DATA / "EIOPA_RFR_20261031_Term_Structures.xlsx")


@pytest.fixture(scope="session")
def ecb_par():
    return load_ecb_par_yields(DATA / "ecb_aaa_par_20261030.csv")


@pytest.fixture(scope="session")
def tree(eiopa):
    return HullWhiteTree(eiopa, A, SIGMA, horizon=10.0, dt=1 / 24)


@pytest.fixture(scope="session")
def fine_tree(eiopa):
    return HullWhiteTree(eiopa, A, SIGMA, horizon=10.0, dt=1 / 96)
