"""設定載入：.env、network.yaml、shows/<id>/（show.yaml, soul.md, theme.md, pronunciations.yaml）。"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_env(root: Path = REPO_ROOT) -> None:
    """載入 repo 根的 .env（若存在）。"""
    from dotenv import load_dotenv
    env = root / ".env"
    if env.exists():
        load_dotenv(str(env))


@dataclass
class ShowContext:
    show_id: str
    root: Path
    show_dir: Path
    network: dict
    show: dict
    soul: str
    theme: str
    pronunciations: dict

    @property
    def ref_wav(self) -> str:
        # hosts[0].voice_ref 相對 repo 根
        vr = self.show["hosts"][0]["voice_ref"]
        return str(self.root / vr)

    @property
    def ref_text_path(self) -> Path:
        return self.show_dir / "voice_ref_text.txt"

    def episode_dir(self, episode_id: str) -> Path:
        d = self.show_dir / "episodes" / episode_id
        d.mkdir(parents=True, exist_ok=True)
        return d


def load_show(show_id: str, root: Path = REPO_ROOT) -> ShowContext:
    show_dir = root / "shows" / show_id
    if not show_dir.exists():
        raise FileNotFoundError(f"show 不存在：{show_dir}")
    network = yaml.safe_load((root / "network.yaml").read_text())
    show = yaml.safe_load((show_dir / "show.yaml").read_text())
    soul = (show_dir / "soul.md").read_text()
    theme = (show_dir / "theme.md").read_text()
    pron_path = show_dir / "pronunciations.yaml"
    pron = yaml.safe_load(pron_path.read_text()) if pron_path.exists() else {}
    return ShowContext(
        show_id=show_id, root=root, show_dir=show_dir,
        network=network, show=show, soul=soul, theme=theme,
        pronunciations=pron or {},
    )
