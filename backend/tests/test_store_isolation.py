from pathlib import Path

import pytest

from app import store as store_module


def _store_config_type():
    config_type = getattr(store_module, "StoreConfig", None)
    assert config_type is not None, "StoreConfig must define isolated storage settings"
    return config_type


def test_global_test_store_uses_session_temporary_directory():
    assert store_module.STORE_CONFIG.environment == "test"
    assert store_module.STORE_CONFIG.data_dir != store_module.DEFAULT_DATA_DIR
    assert store_module.store.allow_reset is True
    assert store_module.store.db_path.parent == store_module.STORE_CONFIG.data_dir


def test_test_environment_uses_explicit_temporary_data_directory(tmp_path):
    config = _store_config_type().from_environment(
        {
            "CONTRACT_REVIEW_ENV": "test",
            "CONTRACT_REVIEW_DATA_DIR": str(tmp_path),
        },
        root_dir=store_module.ROOT_DIR,
    )

    assert config.environment == "test"
    assert config.data_dir == tmp_path.resolve()
    assert config.db_path == tmp_path.resolve() / "review.db"
    assert config.upload_dir == tmp_path.resolve() / "uploads"
    assert config.allow_reset is True


def test_test_environment_without_data_directory_fails_closed():
    with pytest.raises(RuntimeError, match="CONTRACT_REVIEW_DATA_DIR"):
        _store_config_type().from_environment(
            {"CONTRACT_REVIEW_ENV": "test"},
            root_dir=store_module.ROOT_DIR,
        )


def test_test_environment_rejects_default_data_directory():
    with pytest.raises(RuntimeError, match="default data directory"):
        _store_config_type().from_environment(
            {
                "CONTRACT_REVIEW_ENV": "test",
                "CONTRACT_REVIEW_DATA_DIR": str(store_module.DEFAULT_DATA_DIR),
            },
            root_dir=store_module.ROOT_DIR,
        )


def test_test_environment_rejects_directory_nested_under_default_data():
    with pytest.raises(RuntimeError, match="default data directory"):
        _store_config_type().from_environment(
            {
                "CONTRACT_REVIEW_ENV": "test",
                "CONTRACT_REVIEW_DATA_DIR": str(store_module.DEFAULT_DATA_DIR / "nested-test"),
            },
            root_dir=store_module.ROOT_DIR,
        )


def test_reset_rejects_protected_default_directory(tmp_path):
    protected_data_dir = tmp_path / "protected-data"
    protected_data_dir.mkdir()
    db_path = protected_data_dir / "review.db"
    upload_dir = protected_data_dir / "uploads"
    guarded_store = store_module.PersistentStore(
        db_path=db_path,
        upload_dir=upload_dir,
        allow_reset=True,
        protected_data_dir=protected_data_dir,
    )

    with pytest.raises(RuntimeError, match="protected data directory"):
        guarded_store.reset()


def test_reset_requires_explicit_permission(tmp_path):
    data_dir = tmp_path / "development-data"
    guarded_store = store_module.PersistentStore(
        db_path=data_dir / "review.db",
        upload_dir=data_dir / "uploads",
        allow_reset=False,
        protected_data_dir=tmp_path / "protected-data",
    )

    with pytest.raises(RuntimeError, match="disabled"):
        guarded_store.reset()


def test_reset_clears_only_explicitly_allowed_test_store(tmp_path):
    data_dir = tmp_path / "test-data"
    test_store = store_module.PersistentStore(
        db_path=data_dir / "review.db",
        upload_dir=data_dir / "uploads",
        allow_reset=True,
        protected_data_dir=tmp_path / "protected-data",
    )
    task = store_module.ReviewTask(
        project_name="隔离测试",
        contract_type="施工合同",
        review_stance="甲方审查",
        created_by="测试",
    )
    test_store.save_task(task)

    test_store.reset()

    assert test_store.tasks == {}
    assert test_store.upload_dir == data_dir / "uploads"
    assert test_store.upload_dir.exists()
    assert Path(test_store.db_path).exists()
