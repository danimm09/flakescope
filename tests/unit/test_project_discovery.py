from pathlib import Path

from runvariance.project_discovery import detect_project_ecosystems


def test_detects_multiple_ecosystems_in_a_monorepo(tmp_path: Path) -> None:
    for marker in ("pyproject.toml", "package.json", "go.mod", "Cargo.toml", "pom.xml"):
        (tmp_path / marker).write_text("{}", encoding="utf-8")

    found = detect_project_ecosystems(tmp_path)

    names = {item.ecosystem for item in found}
    assert names == {"Python", "JavaScript / TypeScript", "Go", "Rust", "Java / JVM (Maven)"}
    python = next(item for item in found if item.ecosystem == "Python")
    assert python.native_runner == "pytest (native execution)"
    node = next(item for item in found if item.ecosystem == "JavaScript / TypeScript")
    assert "JUnit XML" in node.import_hint


def test_unknown_project_still_has_no_false_detection(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("hello", encoding="utf-8")
    assert detect_project_ecosystems(tmp_path) == []


def test_detects_dotnet_solutions_and_projects(tmp_path: Path) -> None:
    (tmp_path / "App.sln").write_text("", encoding="utf-8")
    (tmp_path / "App.csproj").write_text("", encoding="utf-8")
    found = detect_project_ecosystems(tmp_path)
    assert len(found) == 1
    assert found[0].ecosystem == ".NET"
    assert set(found[0].markers) == {"App.sln", "App.csproj"}


def test_detects_additional_ecosystems(tmp_path: Path) -> None:
    for marker in ("pubspec.yaml", "mix.exs", "build.sbt", "CMakeLists.txt", "DESCRIPTION", "Package.swift"):
        (tmp_path / marker).write_text("# marker\n", encoding="utf-8")
    (tmp_path / "sample.Rproj").write_text("Version: 1.0\n", encoding="utf-8")

    found = {item.ecosystem for item in detect_project_ecosystems(tmp_path)}

    assert {"Dart / Flutter", "Elixir", "Scala / SBT", "C / C++", "R", "Swift / Apple platforms"} <= found
    r_project = next(item for item in detect_project_ecosystems(tmp_path) if item.ecosystem == "R")
    assert "sample.Rproj" in r_project.markers
