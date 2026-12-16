"""Lightweight project-ecosystem discovery for better first-run guidance.

Discovery is intentionally shallow: only project-root marker files are read.
It never executes build tools or inspects source contents.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ProjectDetection:
    ecosystem: str
    markers: tuple[str, ...]
    native_runner: str | None
    import_hint: str


def detect_project_ecosystems(root: Path) -> list[ProjectDetection]:
    """Return ecosystems indicated by marker files in *root*.

    Multiple ecosystems are allowed (for example a monorepo containing Python
    and Node.js packages). No marker is treated as proof that a test runner is
    configured; this is discovery guidance only.
    """
    checks: list[tuple[str, tuple[str, ...], str | None, str]] = [
        (
            "Python",
            ("pyproject.toml", "pytest.ini", "tox.ini", "setup.cfg", "requirements.txt"),
            "pytest (native execution)",
            "Install pytest in the project interpreter, then run `runvariance run`.",
        ),
        (
            "JavaScript / TypeScript",
            ("package.json", "pnpm-lock.yaml", "yarn.lock", "package-lock.json"),
            None,
            "Repeat your runner with `runvariance repeat` and a JUnit XML reporter, or import existing JUnit XML reports with `runvariance import`.",
        ),
        (
            "Java / JVM (Maven)",
            ("pom.xml",),
            None,
            "Use `runvariance repeat` with a per-run Surefire reports directory, or import existing XML reports.",
        ),
        (
            "Java / JVM (Gradle)",
            ("build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"),
            None,
            "Repeat Gradle with a per-run JUnit output directory, or import existing XML reports.",
        ),
        (
            "Go",
            ("go.mod",),
            None,
            "Use a JUnit reporter such as gotestsum with `runvariance repeat`, or import existing reports.",
        ),
        (
            "Rust",
            ("Cargo.toml",),
            None,
            "Use a JUnit reporter with `runvariance repeat`, or import existing reports.",
        ),
        (
            "PHP",
            ("composer.json", "phpunit.xml", "phpunit.xml.dist"),
            None,
            "Use PHPUnit or another runner with `runvariance repeat` and a JUnit output path.",
        ),
        (
            "Ruby",
            ("Gemfile", ".rspec"),
            None,
            "Use an RSpec/JUnit-compatible reporter with `runvariance repeat`, or import existing reports.",
        ),
        (
            "Dart / Flutter",
            ("pubspec.yaml",),
            None,
            "Use a reporter/converter with `runvariance repeat`, or import existing compatible JUnit XML.",
        ),
        (
            "Scala / SBT",
            ("build.sbt",),
            None,
            "Configure an SBT JUnit reporter and use `runvariance repeat`, or import existing reports.",
        ),
        (
            "Elixir",
            ("mix.exs",),
            None,
            "Configure an ExUnit JUnit reporter and use `runvariance repeat`, or import existing reports.",
        ),
        (
            "Haskell",
            ("cabal.project", "stack.yaml"),
            None,
            "Use a JUnit reporter/converter with `runvariance repeat`, or import existing compatible XML.",
        ),
        (
            "Perl",
            ("cpanfile", "Makefile.PL"),
            None,
            "Configure a Perl JUnit reporter and use `runvariance repeat`, or import existing reports.",
        ),
        (
            "R",
            ("DESCRIPTION", "*.Rproj"),
            None,
            "Use a testthat-compatible JUnit reporter with `runvariance repeat`, or convert existing results.",
        ),
        (
            "C / C++",
            ("CMakeLists.txt", "meson.build", "conanfile.py", "CMakePresets.json"),
            None,
            "Configure a JUnit-compatible reporter/converter, then use `runvariance repeat` or import reports.",
        ),
    ]

    found: list[ProjectDetection] = []
    for ecosystem, marker_names, native_runner, hint in checks:
        matched_markers: list[str] = []
        for marker in marker_names:
            if "*" in marker or "?" in marker or "[" in marker:
                matched_markers.extend(path.name for path in root.glob(marker) if path.is_file())
            elif (root / marker).is_file():
                matched_markers.append(marker)
        matched = tuple(sorted(set(matched_markers)))
        if matched:
            # Avoid reporting lockfiles as a separate ecosystem: all listed
            # markers in this group belong to the same ecosystem.
            found.append(ProjectDetection(ecosystem, matched, native_runner, hint))

    dotnet_markers = tuple(
        sorted(
            [path.name for path in root.glob("*.sln")]
            + [path.name for path in root.glob("*.slnx")]
            + [path.name for path in root.glob("*.csproj")]
        )
    )
    swift_markers = tuple(
        sorted(
            (["Package.swift"] if (root / "Package.swift").is_file() else [])
            + [path.name for path in root.glob("*.xcodeproj") if path.is_dir()]
            + [path.name for path in root.glob("*.xcworkspace") if path.is_dir()]
        )
    )
    if swift_markers:
        found.append(
            ProjectDetection(
                "Swift / Apple platforms",
                swift_markers,
                None,
                "Use XCTest result export/conversion and `runvariance repeat`, or import existing compatible XML.",
            )
        )

    if dotnet_markers:
        found.append(
            ProjectDetection(
                ".NET",
                dotnet_markers,
                None,
                "Use `runvariance repeat` with a JUnit-compatible test logger, or import existing reports.",
            )
        )

    return found
