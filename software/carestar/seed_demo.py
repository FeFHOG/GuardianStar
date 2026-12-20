"""Luna synthetic fixture. Run explicitly once, never reseed at app startup."""
from pathlib import Path
if __package__:
    from . import life_archive
    from .companion import DEMO_DIR
else:
    import life_archive
    from companion import DEMO_DIR


def seed(directory=DEMO_DIR):
    """安装人生档案（11 位家人/乡亲、48 段回忆与两跳关系）到指定目录"""
    data = life_archive.build()
    return life_archive.install(data, Path(directory))


if __name__ == "__main__":
    data = life_archive.build()
    graph = life_archive.install(data, DEMO_DIR)
    print("demo ready", len(data["nodes"]), "nodes", len(data["edges"]), "edges")
