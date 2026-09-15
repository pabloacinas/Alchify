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
    payload=p.video_payload({"first_frame":str(frame),"prompt":"One action","duration":6,"resolution":"1080p","aspect_ratio":"9:16"})
    assert payload["parameters"]["durationSeconds"]==6
    assert payload["parameters"]["sampleCount"]==1
    assert payload["parameters"]["generateAudio"] is False
    assert payload["parameters"]["resolution"] == "1080p"
    assert base64.b64decode(payload["instances"][0]["image"]["bytesBase64Encoded"])==b"fixture"


def test_vertex_video_contract_first_last_frame(tmp_path):
    p=provider(); first=tmp_path/"first.png"; last=tmp_path/"last.png"
    first.write_bytes(b"first"); last.write_bytes(b"last")
    payload=p.video_payload({"first_frame":str(first),"last_frame":str(last),"prompt":"Match ending","duration":4,"resolution":"720p","aspect_ratio":"16:9"})
    instance=payload["instances"][0]
    assert base64.b64decode(instance["image"]["bytesBase64Encoded"]) == b"first"
    assert base64.b64decode(instance["lastFrame"]["bytesBase64Encoded"]) == b"last"
    assert payload["parameters"]["aspectRatio"] == "16:9"


def test_vertex_video_contract_text_to_video():
    p=provider()
    payload=p.video_payload({"prompt":"One simple shot","duration":4,"resolution":"720p","aspect_ratio":"9:16","native_audio":True})
    assert payload["instances"] == [{"prompt":"One simple shot"}]
    assert payload["parameters"]["generateAudio"] is True


def test_vertex_tts_contract_payload_and_pcm_to_wav(tmp_path):
    p=provider(); p.s.root=tmp_path
    captured=[]
    pcm=b"\x00\x00" * 240
    p._post=lambda url, body: captured.append((url, body)) or {"candidates":[{"content":{"parts":[{"inlineData":{"data":base64.b64encode(pcm).decode()}}]}}]}
    result=p.submit("voice", {"script":{"blocks":[{"text":"Hola","id":"a"}]},"model":"gemini-3.1-flash-tts-preview","location":"global","direction":{"base_voice":"Kore","style_instructions":"Cercano","tone_emotion":"alegre","pace":"ágil","accent":"español de España","locale":"es-ES","audio_tags":["[sonríe]"]}}, "job")
    assert "/v1beta1/" in captured[0][0] and captured[0][0].endswith(":generateContent")
    assert captured[0][1]["generationConfig"]["speechConfig"]["languageCode"] == "es-ES"
    assert result["result"]["voice_id"] == "Kore"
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
