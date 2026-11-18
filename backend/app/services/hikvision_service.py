import json
import logging
import uuid
import xml.etree.ElementTree as ET
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.core.time import today_local

logger = logging.getLogger(__name__)


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _is_success_payload(data: dict) -> bool:
    """Interpret the ISAPI response envelope.

    Newer firmware returns ``{"statusCode": 1, "statusString": "OK"}`` while
    older firmware uses ``statusCode: 0``.  Some endpoints return an empty body
    on success.  A response must never be treated as successful merely because
    the HTTP status is 200: Hikvision reports most validation errors that way.
    """
    status_code = _text(data.get("statusCode"))
    status_string = _text(data.get("statusString")).lower()
    sub_status = _text(data.get("subStatusCode")).lower()

    # A concrete error sub-status always wins, even on firmware that reports
    # statusString "OK" for the HTTP-level request.
    if sub_status and sub_status not in {"ok", "success"}:
        return False
    if status_string == "ok" or sub_status in {"ok", "success"}:
        return True
    if status_code in {"", "0", "1"} and status_string in {"", "ok"}:
        return True
    return False


def _error_text(data: dict) -> str:
    status_string = _text(data.get("statusString")) or "Device error"
    sub_status = _text(data.get("subStatusCode"))
    error_msg = _text(data.get("errorMsg"))
    code = _text(data.get("statusCode"))
    parts = [status_string]
    if sub_status and sub_status.lower() != "ok":
        parts.append(sub_status)
    if error_msg and error_msg not in parts:
        parts.append(error_msg)
    if code and code not in {"0", "1"}:
        parts.append(f"code {code}")
    return " | ".join(parts)


def _response_haystack(data: dict) -> str:
    return " ".join(
        _text(data.get(key))
        for key in ("subStatusCode", "statusString", "errorMsg", "errorCode")
    ).lower().replace(" ", "")


def _already_exists(data: dict) -> bool:
    haystack = _response_haystack(data)
    return "alreadyexist" in haystack or "alreadyexists" in haystack


def _user_not_found(data: dict) -> bool:
    haystack = _response_haystack(data)
    return (
        "nosuchuser" in haystack
        or "usernotexist" in haystack
        or "userdoesnotexist" in haystack
        or "notexist" in haystack
    )


def _looks_like_invalid_content(data: dict) -> bool:
    haystack = _response_haystack(data)
    return any(
        marker in haystack
        for marker in ("invalidcontent", "badparameters", "notsupport", "notsupported", "invalidoperation")
    )


class HikvisionService:
    def __init__(self):
        self.base_url = settings.HIKVISION_BASE_URL
        self.mock = settings.HIKVISION_MOCK_MODE
        self._auth = httpx.DigestAuth(settings.HIKVISION_USERNAME, settings.HIKVISION_PASSWORD)

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            auth=self._auth,
            timeout=15.0,
            headers={"Accept": "application/json"},
        )

    @staticmethod
    def _evaluate_response(response: httpx.Response) -> dict:
        """Return the parsed ISAPI payload with an explicit ``_ok`` flag."""
        response.raise_for_status()

        data: dict = {}
        if response.content:
            try:
                parsed = response.json()
                if isinstance(parsed, dict):
                    data = parsed
            except ValueError:
                # A few firmware versions answer XML even with ?format=json,
                # and some state-changing calls return an empty body on success.
                body = response.text.strip()
                if body.startswith("<"):
                    try:
                        root = ET.fromstring(body)
                        data = {
                            child.tag.split("}")[-1]: (child.text or "").strip()
                            for child in root.iter()
                            if child is not root
                        }
                    except ET.ParseError:
                        data = {}

        if not data:
            body = response.text.strip()
            # An empty body (or an empty JSON object) is a common success
            # response for state-changing ISAPI calls.  Any other non-empty
            # unrecognized body is an error, not proof that the call worked.
            if body and body != "{}":
                logger.warning("Unrecognized ISAPI response: %s", body[:300])
                return {
                    "statusCode": -1,
                    "statusString": body[:300],
                    "subStatusCode": "unparseableResponse",
                    "_ok": False,
                }
            return {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok", "_ok": True}

        data["_ok"] = _is_success_payload(data)
        return data

    @staticmethod
    def _error_result(data: dict) -> dict:
        return {
            "error": _error_text(data),
            "sub_status": _text(data.get("subStatusCode")),
            "device_response": data,
        }

    @staticmethod
    def _build_user_payload(
        employee_no: str,
        full_name: str,
        begin_time: str,
        end_time: str,
        enabled: bool,
    ) -> dict:
        """Build a complete UserInfo record.

        ``UserInfo/SetUp`` is a full-record replacement on most Hikvision
        terminals.  A partial payload (employeeNo + userType only) can either
        be rejected or wipe the door permissions, so every update sends the
        whole record.

        ``userType`` only accepts normal/visitor/blackList.  Access is denied
        through ``Valid.enable`` instead of the invalid ``userType: "close"``
        used by earlier versions.
        """
        return {
            "UserInfo": {
                "employeeNo": str(employee_no),
                "name": (full_name or "Member")[:64],
                "userType": "normal",
                "Valid": {
                    "enable": bool(enabled),
                    "beginTime": begin_time or f"{today_local().isoformat()}T00:00:00",
                    "endTime": end_time or "2037-12-31T23:59:59",
                    "timeType": "local",
                },
                "doorRight": "1",
                "RightPlan": [{"doorNo": 1, "planTemplateNo": "1"}],
            }
        }

    async def add_user(
        self,
        employee_no: str,
        full_name: str,
        begin_time: str,
        end_time: str,
        enabled: bool = False,
    ) -> dict:
        if self.mock:
            logger.info(f"[MOCK] add_user employeeNo={employee_no} name={full_name}")
            return {"statusCode": 0, "statusString": "OK", "subStatusCode": "ok"}

        # A new member is provisioned with access disabled by default.  The
        # caller can pass enabled=True when the current subscription already
        # grants access (for example a delayed ADD_USER task executed after
        # the subscription was created).
        payload = self._build_user_payload(
            employee_no,
            full_name,
            begin_time,
            end_time,
            enabled=enabled,
        )
        record_url = f"{self.base_url}/ISAPI/AccessControl/UserInfo/Record?format=json"
        setup_url = f"{self.base_url}/ISAPI/AccessControl/UserInfo/SetUp?format=json"

        try:
            async with self._client() as client:
                response = await client.post(record_url, json=payload)
                data = self._evaluate_response(response)

                if data.get("_ok"):
                    return data

                if _already_exists(data):
                    # The employee number already exists on the device (for
                    # example from a previous installation).  Replace the full
                    # record so a stale "enabled" record cannot grant access.
                    logger.info(
                        "Hikvision user %s already exists; replacing the record",
                        employee_no,
                    )
                    response = await client.put(setup_url, json=payload)
                    replaced = self._evaluate_response(response)
                    if replaced.get("_ok"):
                        return replaced
                    return self._error_result(replaced)

                return self._error_result(data)
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Hikvision add_user HTTP %s: %s",
                exc.response.status_code,
                exc.response.text[:500],
            )
            return {
                "error": f"HTTP {exc.response.status_code}: {exc.response.text[:300]}",
                "sub_status": "",
                "device_response": {},
            }
        except httpx.HTTPError as exc:
            logger.error("Hikvision add_user error: %s", exc)
            return {"error": str(exc), "sub_status": "", "device_response": {}}

    async def add_face(
        self,
        employee_no: str,
        image_data: bytes,
    ) -> dict:
        if self.mock:
            logger.info(f"[MOCK] add_face employeeNo={employee_no} image_size={len(image_data)}")
            return {"statusCode": 0, "statusString": "OK", "subStatusCode": "ok"}

        url = f"{self.base_url}/ISAPI/Intelligent/FDLib/FaceDataRecord?format=json"
        meta = json.dumps(
            {"faceLibType": "blackFD", "FDID": "1", "FPID": str(employee_no)},
            ensure_ascii=False,
        )

        # Different firmware families expect a different multipart field name
        # for the JPEG part.  Try the documented "FaceImage" first, then the
        # names used by older terminals.
        last_error: Optional[dict] = None
        for field_name in ("FaceImage", "imgData", "faceImage", "img"):
            boundary = f"----gym{uuid.uuid4().hex}"
            body = (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="FaceDataRecord"\r\n'
                f"Content-Type: application/json\r\n\r\n"
                f"{meta}\r\n"
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{field_name}"; filename="face.jpg"\r\n'
                f"Content-Type: image/jpeg\r\n\r\n"
            ).encode("utf-8") + image_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

            try:
                async with self._client() as client:
                    response = await client.post(
                        url,
                        content=body,
                        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                    )
            except httpx.HTTPStatusError as exc:
                text = exc.response.text[:300]
                last_error = {
                    "error": f"HTTP {exc.response.status_code}: {text}",
                    "sub_status": text,
                    "device_response": {},
                }
                if exc.response.status_code in {400, 404, 415}:
                    logger.info(
                        "Hikvision add_face field %s rejected (%s); trying next",
                        field_name,
                        exc.response.status_code,
                    )
                    continue
                return last_error
            except httpx.HTTPError as exc:
                logger.error("Hikvision add_face error: %s", exc)
                return {"error": str(exc), "sub_status": "", "device_response": {}}

            try:
                data = self._evaluate_response(response)
            except httpx.HTTPStatusError as exc:
                text = exc.response.text[:300]
                last_error = {
                    "error": f"HTTP {exc.response.status_code}: {text}",
                    "sub_status": text,
                    "device_response": {},
                }
                if exc.response.status_code in {400, 404, 415}:
                    continue
                return last_error

            if data.get("_ok"):
                return data

            last_error = self._error_result(data)
            if _looks_like_invalid_content(data):
                logger.info(
                    "Hikvision add_face field %s not accepted by firmware; trying next",
                    field_name,
                )
                continue
            return last_error

        return last_error or {"error": "Face upload failed", "sub_status": "", "device_response": {}}

    async def set_user_type(
        self,
        employee_no: str,
        user_type: str,  # "normal" or "close"
        end_time: Optional[str] = None,
        full_name: Optional[str] = None,
    ) -> dict:
        """Freeze (close) or restore (normal) a user on the terminal."""
        if self.mock:
            logger.info(f"[MOCK] set_user_type employeeNo={employee_no} userType={user_type}")
            return {"statusCode": 0, "statusString": "OK"}

        enabled = user_type == "normal"
        payload = self._build_user_payload(
            employee_no,
            full_name or "Member",
            "",
            end_time or "",
            enabled=enabled,
        )
        setup_url = f"{self.base_url}/ISAPI/AccessControl/UserInfo/SetUp?format=json"
        modify_url = f"{self.base_url}/ISAPI/AccessControl/UserInfo/Modify?format=json"

        try:
            async with self._client() as client:
                response = await client.put(setup_url, json=payload)
                data = self._evaluate_response(response)
                if data.get("_ok"):
                    return data

                if _user_not_found(data):
                    return self._error_result(data)

                # Some firmware versions accept only the partial "Modify"
                # endpoint even though SetUp is documented as a full replace.
                if _looks_like_invalid_content(data):
                    logger.info(
                        "Hikvision SetUp rejected for %s; retrying with Modify",
                        employee_no,
                    )
                    response = await client.put(modify_url, json=payload)
                    modified = self._evaluate_response(response)
                    if modified.get("_ok"):
                        return modified
                    return self._error_result(modified)

                return self._error_result(data)
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Hikvision set_user_type HTTP %s: %s",
                exc.response.status_code,
                exc.response.text[:500],
            )
            return {
                "error": f"HTTP {exc.response.status_code}: {exc.response.text[:300]}",
                "sub_status": "",
                "device_response": {},
            }
        except httpx.HTTPError as exc:
            logger.error("Hikvision set_user_type error: %s", exc)
            return {"error": str(exc), "sub_status": "", "device_response": {}}

    async def delete_user(self, employee_no: str) -> dict:
        if self.mock:
            logger.info(f"[MOCK] delete_user employeeNo={employee_no}")
            return {"statusCode": 0, "statusString": "OK"}

        payload = {"UserInfoDelCond": {"EmployeeNoList": [{"employeeNo": str(employee_no)}]}}
        url = f"{self.base_url}/ISAPI/AccessControl/UserInfo/Delete?format=json"
        try:
            async with self._client() as client:
                response = await client.put(url, json=payload)
                data = self._evaluate_response(response)
                if data.get("_ok"):
                    return data
                # Deleting an already missing user is a success for an
                # idempotent outbox task.
                if _user_not_found(data):
                    return {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}
                return self._error_result(data)
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Hikvision delete_user HTTP %s: %s",
                exc.response.status_code,
                exc.response.text[:500],
            )
            return {
                "error": f"HTTP {exc.response.status_code}: {exc.response.text[:300]}",
                "sub_status": "",
                "device_response": {},
            }
        except httpx.HTTPError as exc:
            logger.error("Hikvision delete_user error: %s", exc)
            return {"error": str(exc), "sub_status": "", "device_response": {}}


hikvision_service = HikvisionService()
