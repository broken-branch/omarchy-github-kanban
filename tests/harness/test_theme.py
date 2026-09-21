"""Pure standard-library parser tests: no desktop or account required."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("theme", Path(__file__).resolve().parents[2] / "app/Commons/theme.py")
theme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(theme)


class ThemeParser(unittest.TestCase):
    def test_lane_chains_skip_colors_taken_by_earlier_lanes(self):
        colors = {
            "foreground": "#eeeeee", "background": "#101010",
            "accent": "#111111", "blue": "#121212", "cyan": "#131313",
            "yellow": "#222222", "orange": "#232323", "bright_yellow": "#242424",
            "magenta": "#111111", "bright_magenta": "#333333",
            "red": "#333333", "bright_red": "#444444",
            "green": "#111111", "bright_green": "#555555",
        }
        palette = theme.palette_from(colors)
        lanes, sources = theme.resolve_lanes(palette, colors.keys(), palette["accent"])
        self.assertEqual(palette["bright_magenta"], "#333333")
        self.assertEqual(lanes, {
            "ready": "#111111", "working": "#222222", "review": "#333333",
            "blocked": "#444444", "merged": "#555555",
        })
        self.assertEqual(sources, {
            "ready": "accent", "working": "yellow", "review": "bright_magenta",
            "blocked": "bright_red", "merged": "bright_green",
        })

    def test_exhausted_lane_chains_report_current_role_fallbacks(self):
        colors = {"foreground": "#eeeeee", "background": "#111111"}
        palette = theme.palette_from(colors)
        lanes, sources = theme.resolve_lanes(palette, colors.keys(), "#123456")
        self.assertEqual(lanes, {
            "ready": theme.FALLBACK["accent"],
            "working": "#eeeeee",
            "review": theme.FALLBACK["muted"],
            "blocked": theme.FALLBACK["urgent"],
            "merged": "#123456",
        })
        self.assertEqual(sources, {
            "ready": "fallback:accent", "working": "fallback:foreground",
            "review": "fallback:muted", "blocked": "fallback:urgent",
            "merged": "fallback:popups.border",
        })

    def test_all_named_state_colors_resolve_in_each_snapshot(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            folder = home / ".local/state/omarchy/current/theme"
            folder.mkdir(parents=True)
            for shade in ("#123456", "#abcdef"):
                (folder / "colors.toml").write_text("\n".join(f'{name}="{shade}"' for name in theme.FALLBACK))
                for name in theme.FALLBACK:
                    with self.subTest(shade=shade, name=name):
                        (folder / "shell.toml").write_text(f'[controls]\nfocus-color="{name}"\n[style]\nnormal-border="{name}"\n')
                        tokens = theme.snapshot(home)["shell"]
                        self.assertEqual(tokens["controls.focus-color"], shade)
                        self.assertEqual(tokens["style.normal-border"], shade)

    def test_font_family_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            folder = home / ".local/state/omarchy/current/theme"
            folder.mkdir(parents=True)
            (folder / "colors.toml").write_text('foreground="#123456"')
            for invalid in ('12', '""', '" "', 'false'):
                (folder / "shell.toml").write_text(f'[font]\nfamily={invalid}\n')
                with self.assertRaises(ValueError):
                    theme.snapshot(home)

    def test_precedence_reset_and_malformed(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            folder = home / ".local/state/omarchy/current/theme"
            folder.mkdir(parents=True)
            colors = folder / "colors.toml"
            colors.write_text('foreground="#eeeeee"\nbackground="#111111"\ncolor4="#123456"\naccent="#abcdef"\n')
            (folder / "shell.toml").write_text('[font]\nbase-size=16\n[popups]\ntext="#fedcba"\n')
            override = home / ".config/omarchy/shell.toml"
            override.parent.mkdir(parents=True)
            override.write_text('[font]\nbase-size=18\n')
            result = theme.snapshot(home)
            self.assertEqual(result["palette"]["accent"], "#abcdef")
            self.assertEqual(result["shell"]["font.base-size"], 18)
            self.assertEqual(result["shell"]["popups.text"], "#fedcba")
            override.write_text('[hyprland]\nactive-border="rgba(123456ff) rgba(abcdef88) 45deg"\n[popups]\nborder="hyprland.active-border"\n')
            self.assertEqual(theme.snapshot(home)["shell"]["popups.border"], "#ff123456")
            override.unlink()
            self.assertEqual(theme.snapshot(home)["shell"]["font.base-size"], 16)
            (folder / "shell.toml").unlink()
            colors.write_text('foreground="#aaaaaa"\nbackground="#111111"\n')
            result = theme.snapshot(home)
            self.assertEqual(result["shell"], {})
            self.assertEqual(result["palette"]["accent"], theme.FALLBACK["accent"])
            for invalid in ('', 'foreground = [', 'foreground="execute()"'):
                colors.write_text(invalid)
                with self.assertRaises(ValueError):
                    theme.snapshot(home)
            colors.unlink()
            with self.assertRaises(ValueError):
                theme.snapshot(home)


if __name__ == "__main__":
    unittest.main()
