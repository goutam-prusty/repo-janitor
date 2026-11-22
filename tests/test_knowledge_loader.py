from pathlib import Path

from app.knowledge_loader import GLOBAL_FILES, PROJECT_FILES, load_knowledge, missing_files, update_knowledge_file

ROOT = Path(__file__).resolve().parent.parent / "knowledge"


def test_shipped_knowledge_bases_are_complete():
    for project in ("dify", "open_webui", "ragflow", "anythingllm", "onyx"):
        assert missing_files(ROOT, project) == [], project


def test_only_selected_project_and_global_files_are_loaded(env):
    k = load_knowledge(env.settings.knowledge_dir, "dummy")
    assert "global rule text" in k.global_text
    assert "PROJECT dummy: ALLOWED_TASKS.md" in k.project_text
    # overview/architecture/stack/commands stay on disk, not in the prompt
    assert "PROJECT_OVERVIEW.md" not in k.project_text and "COMMANDS.md" not in k.project_text


def test_restricted_and_verified_globs_are_parsed(env):
    k = load_knowledge(env.settings.knowledge_dir, "dummy")
    assert k.restricted_globs == ["src/secret_area/**", "**/ee/**"]
    assert k.verified_globs == ["src/**", "docs/**"]


def test_onyx_restricted_globs_include_ee_directories():
    k = load_knowledge(ROOT, "onyx")
    assert "**/ee/**" in k.restricted_globs and "backend/ee/**" in k.restricted_globs
    assert "backend/onyx/connectors/**" in k.verified_globs
    assert not any("ee" in g.split("/") for g in k.verified_globs)


def test_dify_and_open_webui_disabled_banner_detected():
    assert load_knowledge(ROOT, "dify").banner_disabled
    assert load_knowledge(ROOT, "open_webui").banner_disabled
    assert not load_knowledge(ROOT, "ragflow").banner_disabled


def test_prompt_text_is_capped(env):
    k = load_knowledge(env.settings.knowledge_dir, "dummy")
    assert len(k.prompt_text(50)) < 100


def test_manual_update_helper_rejects_unknown_file(env):
    import pytest
    with pytest.raises(ValueError):
        update_knowledge_file(env.settings.knowledge_dir, "dummy", "../../evil.md", "x")
    p = update_knowledge_file(env.settings.knowledge_dir, "dummy", "ALLOWED_TASKS.md", "new")
    assert p.read_text() == "new"
