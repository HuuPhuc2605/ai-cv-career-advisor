import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from app.services.e5_encoder import E5Encoder, MODEL_ID, MODEL_REVISION


def test_tampered_model_is_rejected_before_model_constructor(tmp_path,monkeypatch):
    # No large model/import required to verify the integrity boundary.
    torch=SimpleNamespace(set_num_threads=Mock())
    constructor=Mock()
    monkeypatch.setitem(sys.modules,'torch',torch)
    monkeypatch.setitem(sys.modules,'sentence_transformers',SimpleNamespace(SentenceTransformer=constructor))
    (tmp_path/'weights').write_bytes(b'changed')
    (tmp_path/'cvision-manifest.json').write_text(json.dumps({'modelId':MODEL_ID,
        'revision':MODEL_REVISION,'sha256':{'weights':'0'*64}}))
    with pytest.raises(RuntimeError,match='checksum'):
        E5Encoder(str(tmp_path)).warmup()
    constructor.assert_not_called()
