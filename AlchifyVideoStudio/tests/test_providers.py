from pathlib import Path
from types import SimpleNamespace
import base64
import pytest
from studio.providers import VertexProvider,ProviderError


def provider():
    p=object.__new__(VertexProvider)
    p.s=SimpleNamespace(gcp_project="test",bucket="studio-test",video_location="us-central1")
    return p


def test_vertex_payload_and_async_poll(tmp_path):
    p=provider(); frame=tmp_path/"input.png";frame.write_bytes(b"fixture")
    payload=p.video_payload({"first_frame":str(frame),"prompt":"One action","duration":6})
    assert payload["parameters"]["durationSeconds"]==6
    assert payload["parameters"]["sampleCount"]==1
    assert payload["parameters"]["generateAudio"] is False
    assert base64.b64decode(payload["instances"][0]["image"]["bytesBase64Encoded"])==b"fixture"
    captured=[]
    def post(url,body):captured.append((url,body));return {"done":False}
    p._post=post
    assert p.poll({"id":"projects/test/operations/123","model":"veo-3.1-fast-generate-001"}) is None
    assert captured[0][0].endswith(":fetchPredictOperation")
    assert captured[0][1]=={"operationName":"projects/test/operations/123"}


def test_vertex_rejects_output_outside_bucket():
    p=provider()
    p._post=lambda *_:{"done":True,"response":{"videos":[{"gcsUri":"gs://untrusted/clip.mp4"}]}}
    with pytest.raises(ProviderError,match="bucket"):
        p.poll({"id":"op","model":"veo"})


def test_vertex_http_errors_are_classified():
    p=provider()
    p.http=SimpleNamespace(post=lambda *a,**k:SimpleNamespace(status_code=429,headers={"Retry-After":"42"},text="quota"))
    with pytest.raises(ProviderError) as result:p._post("url",{})
    assert result.value.kind=="quota" and result.value.retry_after==42
