import json
import os
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types


load_dotenv()

GEMINI_MODEL = "gemini-3.5-flash"


class GeminiMappingProvider:
    """Generate advisory source-to-target field mapping suggestions."""

    def __init__(self, api_key=None, model=GEMINI_MODEL, max_attempts=4):
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("Gemini API key not configured. Add GEMINI_API_KEY to your .env file.")

        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.max_attempts = max_attempts

    def suggest_mappings(self, dataframe, profile, target_schema=None):
        if dataframe is None or dataframe.empty:
            raise ValueError("Cannot map an empty dataset.")

        columns = [
            {
                "name": str(column),
                "data_type": str(dataframe[column].dtype),
                **{
                    key: profile.get("columns", {}).get(str(column), {}).get(key, default)
                    for key, default in (
                        ("sample_values", []),
                        ("missing_percentage", 0),
                        ("unique_values", None),
                        ("statistics", {}),
                    )
                },
            }
            for column in dataframe.columns
        ]

        prompt = self._build_prompt(columns)
        last_error = None

        for attempt in range(self.max_attempts):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                if not response.text:
                    raise ValueError("Gemini returned an empty response.")
                return self._parse_response(response.text, columns)

            except Exception as error:
                last_error = error
                if not self._is_temporary_error(error):
                    raise RuntimeError(f"Gemini mapping request failed: {error}") from error
                if attempt < self.max_attempts - 1:
                    time.sleep(2 ** (attempt + 1))

        raise RuntimeError(
            f"Gemini remained unavailable after {self.max_attempts} attempts. Last error: {last_error}"
        ) from last_error

    @staticmethod
    def _is_temporary_error(error):
        return any(term in str(error).lower() for term in (
            "503", "429", "500", "502", "504", "unavailable",
            "resource_exhausted", "rate limit", "high demand",
            "timeout", "connection", "temporarily",
        ))

    @staticmethod
    def _build_prompt(columns):
        return f"""
You are an expert data integration assistant.

For every source column, recommend a clean, descriptive field name.
Preserve the original meaning. Do not invent information.

SOURCE COLUMNS:
{json.dumps(columns, indent=2, default=str)}

RULES:
1. Return one suggestion for each source column where reasonable.
2. Use clear snake_case field names.
3. Consider names, data types and sample values.
4. Do not change the meaning of a field.
5. Do not invent source columns.
6. Give a confidence score between 0 and 1.
7. Explain each suggestion briefly.
8. Keep ambiguous names unchanged rather than guessing.
9. Do not perform data transformations.

Return ONLY valid JSON in this format:
{{
    "mappings": [
        {{
            "source_column": "cust_nm",
            "target_field": "customer_name",
            "confidence": 0.95,
            "reason": "The name suggests a customer name."
        }}
    ]
}}
"""

    @staticmethod
    def _parse_response(response_text, source_columns):
        cleaned = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            response_text.strip(),
            flags=re.IGNORECASE,
        )

        try:
            result = json.loads(cleaned)
        except json.JSONDecodeError as error:
            raise ValueError(f"Gemini returned invalid JSON: {error}") from error

        if not isinstance(result, dict) or not isinstance(result.get("mappings"), list):
            raise ValueError("Gemini must return a JSON object containing a mappings list.")

        valid_sources = {column["name"] for column in source_columns}
        accepted, used_sources, used_targets = [], set(), set()

        for item in result["mappings"]:
            if not isinstance(item, dict):
                continue

            source, target = item.get("source_column"), item.get("target_field")
            try:
                confidence = float(item.get("confidence"))
            except (TypeError, ValueError):
                continue

            if (
                source not in valid_sources
                or not isinstance(target, str)
                or not target.strip()
                or source in used_sources
                or target.strip() in used_targets
                or not 0 <= confidence <= 1
            ):
                continue

            target = target.strip()
            accepted.append({
                "source_column": source,
                "target_field": target,
                "confidence": confidence,
                "reason": str(item.get("reason", "")),
                "status": "Suggested" if confidence >= 0.85 else "Needs review",
            })
            used_sources.add(source)
            used_targets.add(target)

        return {"mappings": accepted}