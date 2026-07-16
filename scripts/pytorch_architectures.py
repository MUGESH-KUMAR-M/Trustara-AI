"""
3 PyTorch architectures for the drift-detection benchmark:
  1. SimpleMLP  (2x64)
  2. DeepMLP    (5x128)
  3. TabularResNet (residual blocks + skip connections)
"""

import torch
import torch.nn as nn


class SimpleMLP(nn.Module):
    def __init__(self, input_dim: int = 15):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class DeepMLP(nn.Module):
    def __init__(self, input_dim: int = 15):
        super().__init__()
        layers = [nn.Linear(input_dim, 128), nn.ReLU()]
        for _ in range(4):
            layers.extend([nn.Linear(128, 128), nn.ReLU()])
        layers.append(nn.Linear(128, 1))
        self.net = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class ResidualBlock(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(dim, dim),
            nn.ReLU(),
            nn.Linear(dim, dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.net(x)


class TabularResNet(nn.Module):
    def __init__(self, input_dim: int = 15, hidden_dim: int = 64, num_blocks: int = 3):
        super().__init__()
        self.input_proj = nn.Linear(input_dim, hidden_dim)
        self.blocks = nn.ModuleList([ResidualBlock(hidden_dim) for _ in range(num_blocks)])
        self.output = nn.Linear(hidden_dim, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = torch.relu(self.input_proj(x))
        for block in self.blocks:
            h = torch.relu(block(h))
        return self.output(h)


ARCHITECTURES = {
    "simple_mlp": SimpleMLP,
    "deep_mlp": DeepMLP,
    "tabular_resnet": TabularResNet,
}
