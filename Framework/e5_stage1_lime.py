"""Stage 1 LIME explanations for genuine routed alerts across supported datasets."""
from time import perf_counter

import numpy as np
import pandas as pd

from e3_matched_fpr import validated_probs
from e6_explanation_audit import PREFIXES, compact_rows, dataset_groups, expand_rows, lime_weight


def select_execution_seeds(configured, requested=None):
    """Validate a per-invocation seed subset without changing manifest scope."""
    configured = list(configured)
    selected = configured if requested is None else list(requested)
    if (not configured or len(set(configured)) != len(configured)
            or not selected or len(set(selected)) != len(selected)
            or not set(selected).issubset(configured)):
        raise ValueError("Execution seeds must be a nonempty, unique subset of configured seeds")
    return selected


class Stage1LimeExplainer:
    """Explain P(Attack) with grouped categorical inputs and real train background."""

    def __init__(self, dataset, meta, train, model, seed, background_rows=512, background=None):
        from lime.lime_tabular import LimeTabularExplainer

        self.dataset = dataset
        self.model = model
        self.columns = list(train.columns)
        self.groups = dataset_groups(dataset, meta, train)
        self.names = []
        for group in self.groups:
            if len(group) == 1:
                self.names.append(self.columns[group[0]])
            elif dataset == "simargl2021-public-LABEL":
                self.names.append("PROTOCOL_MAP")
            else:
                first = self.columns[group[0]]
                self.names.append(next((prefix.rstrip("_") for prefix in PREFIXES
                                        if first.startswith(prefix)), first))
        if background is None:
            rng = np.random.default_rng(seed)
            count = min(background_rows, len(train))
            if count < 2:
                raise ValueError("Stage 1 LIME needs at least two genuine train background rows")
            self.background_indices = np.sort(rng.choice(len(train), count, replace=False))
            background_values = train.iloc[self.background_indices].to_numpy(dtype=np.float64)
        else:
            if list(background.columns) != self.columns or not 2 <= len(background) <= len(train):
                raise ValueError("Stage 1 LIME background schema or size is invalid")
            self.background_indices = None
            background_values = background.to_numpy(dtype=np.float64)
        self.compact_background = compact_rows(background_values, self.groups)
        categorical = [i for i, group in enumerate(self.groups) if len(group) > 1]
        categorical_names = {
            i: ["unknown", *[self.columns[j] for j in self.groups[i]]]
            for i in categorical
        }
        self.engine = LimeTabularExplainer(
            self.compact_background,
            feature_names=self.names,
            categorical_features=categorical or None,
            categorical_names=categorical_names or None,
            class_names=["Normal", "Attack"],
            mode="classification",
            random_state=seed,
        )

    def predict(self, compact):
        compact = np.asarray(compact, dtype=np.float64)
        full = expand_rows(compact, self.groups)
        frame = pd.DataFrame(full, columns=self.columns)
        return validated_probs(self.model.predict_proba(frame), len(frame), 2)

    def explain(self, row, expected_attack_probability, top_k=8, samples=500):
        row = np.asarray(row, dtype=np.float64)
        if row.shape != (len(self.columns),) or not np.isfinite(row).all():
            raise ValueError("Expected one finite, schema-aligned Stage 1 row")
        if not 1 <= top_k <= len(self.groups) or samples < 1:
            raise ValueError("Invalid Stage 1 LIME explanation limits")
        compact_row = compact_rows(row.reshape(1, -1), self.groups)[0]
        start = perf_counter()
        explanation = self.engine.explain_instance(
            compact_row,
            self.predict,
            labels=(1,),
            num_features=min(top_k, len(self.groups)),
            num_samples=samples,
        )
        elapsed_ms = (perf_counter() - start) * 1000
        attack_probability = float(explanation.predict_proba[1])
        if not np.isclose(attack_probability, expected_attack_probability, atol=1e-10, rtol=1e-7):
            raise ValueError("LIME original Attack score disagrees with the Stage 1 model")
        r2 = float(explanation.score)
        if not np.isfinite(r2) or not np.isfinite(elapsed_ms):
            raise ValueError("LIME returned a non-finite fit score or latency")
        weights = lime_weight(explanation, 1, len(self.groups))
        order = np.argsort(-np.abs(weights), kind="stable")[:top_k]
        observed = []
        for index in order:
            group = self.groups[int(index)]
            values = row[list(group)]
            if len(group) == 1:
                value = float(values[0])
            else:
                active = np.flatnonzero(np.isclose(values, 1.0))
                value = self.columns[group[int(active[0])]] if len(active) else "unknown"
            observed.append({"group": self.names[int(index)], "value": value})
        return {
            "target": "P(Attack)",
            "target_space": "probability",
            "attack_probability": attack_probability,
            "surrogate_r2": r2,
            "top_groups": [
                {"group": self.names[int(index)], "weight": float(weights[index])}
                for index in order
            ],
            "observed_values": observed,
            "terms": [
                {"term": str(term), "weight": float(weight)}
                for term, weight in explanation.as_list(label=1)
            ],
            "samples": int(samples),
            "latency_ms": float(elapsed_ms),
        }
