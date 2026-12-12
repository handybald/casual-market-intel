from __future__ import annotations

from pathlib import Path
from typing import Literal, Mapping, Sequence

import pandas as pd


class MacroEventDataset:
    """Small PyTorch-compatible wrapper around the processed Parquet file.

    Normalization parameters are supplied by the caller and never fitted in
    ``__getitem__``. Torch is an optional dependency and imported lazily.
    """

    def __init__(
        self,
        parquet_path: str | Path,
        feature_columns: Sequence[str],
        target_column: str,
        *,
        missing: Literal["raise", "drop", "zero"] = "raise",
        means: Mapping[str, float] | None = None,
        scales: Mapping[str, float] | None = None,
    ) -> None:
        try:
            import torch
        except ImportError as exc:
            raise ImportError("Install the optional dependency with: pip install -e '.[torch]'") from exc

        self._torch = torch
        self.feature_columns = list(feature_columns)
        self.target_column = target_column
        selected = [*self.feature_columns, self.target_column]
        frame = pd.read_parquet(parquet_path, columns=selected)
        if missing == "raise" and frame.isna().any().any():
            missing_columns = frame.columns[frame.isna().any()].tolist()
            raise ValueError(f"Missing values in columns: {missing_columns}")
        if missing == "drop":
            frame = frame.dropna().reset_index(drop=True)
        elif missing == "zero":
            frame = frame.fillna(0.0)
        elif missing != "raise":
            raise ValueError("missing must be one of: raise, drop, zero")

        means = means or {}
        scales = scales or {}
        for column in self.feature_columns:
            scale = float(scales.get(column, 1.0))
            if scale == 0:
                raise ValueError(f"Normalization scale for {column} cannot be zero")
            frame[column] = (frame[column] - float(means.get(column, 0.0))) / scale
        self._features = frame[self.feature_columns].to_numpy(dtype="float32")
        self._targets = frame[self.target_column].to_numpy(dtype="float32")

    def __len__(self) -> int:
        return len(self._targets)

    def __getitem__(self, index: int):
        return (
            self._torch.from_numpy(self._features[index]),
            self._torch.tensor(self._targets[index], dtype=self._torch.float32),
        )

