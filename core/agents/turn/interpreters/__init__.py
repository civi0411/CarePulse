"""Plugin Registry cho 10 Panel CLS Tất định + 6 Multimodal Paraclinical Plugins."""
from core.agents.turn.interpreters.base import (
    IPanelInterpreter,
    PanelInterpretation,
    PanelInterpreterRegistry,
)
from core.agents.turn.interpreters.multimodal import (
    BedsideContinuousPlugin,
    FunctionalEndoscopyPlugin,
    IParaclinicalPlugin,
    ImagingPACSPlugin,
    LISCorePlugin,
    MicrobiologyMolecularPlugin,
    MultimodalParaclinicalDispatcher,
    PathologyCytologyPlugin,
    default_multimodal_dispatcher,
)
from core.agents.turn.interpreters.panels import (
    EndocrineMetabolicInterpreter,
    HematologyCoagInterpreter,
    MetabolicRenalAbgInterpreter,
    UrinalysisFluidInterpreter,
    build_default_panel_registry,
    default_panel_registry,
)
from core.agents.turn.interpreters.panels_extended import (
    CardiacSepsisInterpreter,
    HepaticBiliaryInterpreter,
    ImagingFunctionalInterpreter,
    ImmunologyTumorInterpreter,
    MicrobiologyWiscaInterpreter,
    PathologyCytologyInterpreter,
)

__all__ = [
    "IPanelInterpreter",
    "PanelInterpretation",
    "PanelInterpreterRegistry",
    "IParaclinicalPlugin",
    "LISCorePlugin",
    "ImagingPACSPlugin",
    "FunctionalEndoscopyPlugin",
    "MicrobiologyMolecularPlugin",
    "PathologyCytologyPlugin",
    "BedsideContinuousPlugin",
    "MultimodalParaclinicalDispatcher",
    "default_multimodal_dispatcher",
    "MetabolicRenalAbgInterpreter",
    "HematologyCoagInterpreter",
    "EndocrineMetabolicInterpreter",
    "UrinalysisFluidInterpreter",
    "HepaticBiliaryInterpreter",
    "CardiacSepsisInterpreter",
    "ImmunologyTumorInterpreter",
    "MicrobiologyWiscaInterpreter",
    "ImagingFunctionalInterpreter",
    "PathologyCytologyInterpreter",
    "build_default_panel_registry",
    "default_panel_registry",
]
