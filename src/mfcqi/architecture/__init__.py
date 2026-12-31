"""Architecture analysis: module dependency cycles and change propagation."""

from mfcqi.architecture.analyzer import ArchitectureReport, analyze_architecture
from mfcqi.architecture.graph import DependencyGraph, GraphSummary

__all__ = ["ArchitectureReport", "DependencyGraph", "GraphSummary", "analyze_architecture"]
