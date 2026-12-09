"""Experimental residual DCCSP adaptation; not a reproduction of MultiDCCSP-YOLO."""

import copy

import torch
from torch import nn
from ultralytics.models.yolo.detect import DetectionTrainer
from ultralytics.nn.tasks import DetectionModel


class DCCSPRefinement(nn.Module):
    def __init__(self, channels, dilations=(1, 2, 3)):
        super().__init__()
        hidden = max(channels // 2, 8)
        branch_channels = max(hidden // len(dilations), 4)

        def projection():
            return nn.Sequential(
                nn.Conv2d(channels, hidden, 1, bias=False), nn.BatchNorm2d(hidden), nn.SiLU()
            )

        self.process, self.bypass = projection(), projection()
        self.branches = nn.ModuleList(
            [
                nn.Sequential(
                    nn.Conv2d(hidden, branch_channels, 3, padding=d, dilation=d, bias=False),
                    nn.BatchNorm2d(branch_channels),
                    nn.SiLU(),
                )
                for d in dilations
            ]
        )
        self.fuse = nn.Sequential(
            nn.Conv2d(hidden + branch_channels * len(dilations), channels, 1, bias=False),
            nn.BatchNorm2d(channels),
        )
        self.activation = nn.SiLU()

    def forward(self, x):
        processed = self.process(x)
        features = [self.bypass(x)] + [branch(processed) for branch in self.branches]
        return self.activation(x + self.fuse(torch.cat(features, dim=1)))


class DCCSPDetectionModel(DetectionModel):
    def __init__(self, cfg="yolov9t.yaml", ch=3, nc=None, verbose=True):
        super().__init__(copy.deepcopy(cfg), ch=ch, nc=nc, verbose=verbose)
        eligible = [
            i
            for i, layer in enumerate(self.model)
            if i < len(self.yaml["backbone"]) and type(layer).__name__ == "RepNCSPELAN4"
        ]
        if len(eligible) < 2:
            raise ValueError("DCCSP adaptation requires YOLOv9t's RepNCSPELAN4 backbone stages.")
        self.dccsp_indices = eligible[-2:]
        for i in self.dccsp_indices:
            original = self.model[i]
            wrapped = nn.Sequential(original, DCCSPRefinement(original.cv4.conv.out_channels))
            wrapped.i, wrapped.f = original.i, original.f
            wrapped.type = "RepNCSPELAN4+DCCSPRefinement"
            wrapped.np = sum(parameter.numel() for parameter in wrapped.parameters())
            self.model[i] = wrapped


class DCCSPTrainer(DetectionTrainer):
    def get_model(self, cfg=None, weights=None, verbose=True):
        if weights is not None:
            raise ValueError("The comparison initializes both architectures from scratch.")
        return DCCSPDetectionModel(cfg or "yolov9t.yaml", nc=self.data["nc"], verbose=verbose)
