import numpy as np
import pandas as pd
from typing import Optional, Dict, List
from .temporal_explainer import TemporalExplainer
import logging

logger = logging.getLogger(__name__)

try:
    import torch
    import shap
    HAS_PYTORCH = True
except ImportError:
    HAS_PYTORCH = False


class TrustaraKerasCallback:
    """
    Keras callback to track SHAP values epoch-by-epoch using TemporalExplainer.
    TensorFlow is imported lazily to avoid import-order issues with numpy.
    """
    def __init__(self, explainer: TemporalExplainer, X_sample: pd.DataFrame, track_every_n_epochs: int = 1):
        self.explainer = explainer
        self.X_sample = X_sample
        self.track_every_n_epochs = track_every_n_epochs
        self.model = None

    def set_model(self, model):
        self.model = model

    def on_epoch_end(self, epoch: int, logs: Optional[dict] = None):
        if (epoch + 1) % self.track_every_n_epochs == 0:
            logger.info(f"TrustaraKerasCallback: Tracking epoch {epoch + 1}")
            self.explainer.track_epoch(
                model=self.model,
                X_sample=self.X_sample,
                epoch=epoch + 1,
                explainer_type='kernel'
            )


if HAS_PYTORCH:
    class TrustaraPyTorchCallback:
        """
        PyTorch callback (for manual training loops) that computes SHAP values
        via GradientExplainer on a fixed 200-sample validation subset every epoch,
        then feeds the ranking into TemporalExplainer's Kendall-tau detection.
        """
        def __init__(
            self,
            explainer: TemporalExplainer,
            X_val: np.ndarray,
            val_batch_size: int = 200,
            track_every_n_epochs: int = 1,
            device: str = "cpu",
        ):
            self.explainer = explainer
            self.X_val = torch.FloatTensor(X_val[:val_batch_size])
            self.track_every_n_epochs = track_every_n_epochs
            self.device = device
            self.feature_names = [f"feature_{i}" for i in range(X_val.shape[1])]

        def on_epoch_end(self, model: torch.nn.Module, epoch: int):
            if (epoch + 1) % self.track_every_n_epochs != 0:
                return

            model.eval()
            X_val = self.X_val.to(self.device)

            try:
                grad_explainer = shap.GradientExplainer(model, X_val)
                shap_values = grad_explainer.shap_values(X_val)
            except Exception as e:
                logger.warning(f"GradientExplainer failed at epoch {epoch+1}: {e}")
                return

            if isinstance(shap_values, list):
                shap_values = shap_values[0]
            shap_values = np.array(shap_values)

            avg_shap = np.abs(shap_values).mean(axis=0).flatten()
            feature_importance = {
                f: float(v) for f, v in zip(self.feature_names, avg_shap)
            }
            feature_importance = dict(
                sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)
            )

            epoch_data = {
                "epoch": epoch + 1,
                "feature_importance": feature_importance,
                "top_features": list(feature_importance.keys())[:5],
            }

            self.explainer.shap_history.append(epoch_data)
            if len(self.explainer.shap_history) > 1:
                self.explainer._detect_critical_moments()

            logger.info(
                f"TrustaraPyTorchCallback: Epoch {epoch+1} tracked, "
                f"top_feature={list(feature_importance.keys())[0]}"
            )
else:
    class TrustaraPyTorchCallback:
        def __init__(self, *args, **kwargs):
            raise ImportError("PyTorch / SHAP not available")
