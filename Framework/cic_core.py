"""Train and use a fresh CICIDS-2017 two-stage bundle from source flow CSVs."""
from nsl_core import CIC_DATASET, main


if __name__ == "__main__":
    main(CIC_DATASET)
