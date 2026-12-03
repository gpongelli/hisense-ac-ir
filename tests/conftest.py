"""Load the integration package without executing its Home Assistant __init__."""

from pathlib import Path
import sys
import types

INTEGRATION_DIR = (
    Path(__file__).parent.parent / "custom_components" / "hisense_ac_ir"
)
package = types.ModuleType("hisense_ac_ir")
package.__path__ = [str(INTEGRATION_DIR)]
sys.modules["hisense_ac_ir"] = package
