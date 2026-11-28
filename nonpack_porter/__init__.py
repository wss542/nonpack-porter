"""nonpack-porter — 把 Minecraft 1.21+ 的数据包/资源包降级成 1.20.1 可用的兼容包。

只依赖 Python 标准库，不需要 Minecraft、Java 或任何第三方包。
"""

from .converter import ConversionReport, convert_pack
from .mcmeta import downgrade_mcmeta
from .recipes import convert_recipe

__version__ = "1.0.0"
__all__ = [
    "__version__",
    "ConversionReport",
    "convert_pack",
    "downgrade_mcmeta",
    "convert_recipe",
]
