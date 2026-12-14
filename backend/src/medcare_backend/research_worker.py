"""Run in the ML environment so the web backend need not import the training stack."""
import json
import math
from pathlib import Path
import sys


def run(artifact, features):
    import joblib
    import pandas as pd

    model = joblib.load(artifact)
    # Older serialized models retained the training metric list as a string.
    model.set_params(n_jobs=1, eval_metric="logloss")
    columns = [str(name) for name in model.feature_names_in_]
    if features is None:
        return {"features": columns}
    missing, extra = set(columns) - features.keys(), features.keys() - set(columns)
    if missing or extra:
        return {"missing": sorted(missing), "extra": sorted(extra)}
    if list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected model classes")
    score = float(model.predict_proba(pd.DataFrame([[features[key] for key in columns]], columns=columns))[0, 1])
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Invalid model score")
    return {"model": artifact.stem, "score": score}


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), json.load(sys.stdin)), allow_nan=False))
