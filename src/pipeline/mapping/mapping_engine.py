class MappingEngine:
    """Coordinate AI-assisted and manual schema mapping."""

    def __init__(self, ai_provider=None):
        self.ai_provider = ai_provider

    @staticmethod
    def _validate_target_schema(schema):
        if not isinstance(schema, list) or not schema:
            raise ValueError("A target schema must contain at least one field.")

        names = []
        for i, field in enumerate(schema):
            if not isinstance(field, dict):
                raise ValueError(f"Target field {i + 1} must be a dictionary.")

            name, data_type = field.get("name"), field.get("data_type")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Target field {i + 1} needs a non-empty name.")
            if not isinstance(data_type, str) or not data_type.strip():
                raise ValueError(f"Target field '{name}' needs a data type.")
            names.append(name.strip())

        if len(names) != len(set(names)):
            raise ValueError("Target field names must be unique.")

    @staticmethod
    def _reject(rejected, suggestion, reason):
        rejected.append({"suggestion": suggestion, "reason": reason})

    def suggest_mappings(self, dataframe, profile, target_schema=None):
        if dataframe is None or dataframe.empty:
            raise ValueError("A non-empty source dataset is required.")
        if self.ai_provider is None:
            raise RuntimeError(
                "No AI provider configured. Configure Gemini to generate mapping suggestions."
            )
        if target_schema is not None:
            self._validate_target_schema(target_schema)

        sources = [str(column) for column in dataframe.columns]
        response = self.ai_provider.suggest_mappings(
            dataframe, profile, target_schema
        )

        if isinstance(response, dict):
            suggestions = response.get("mappings", [])
        elif isinstance(response, list):
            suggestions = response
        else:
            raise ValueError("AI provider returned an invalid mapping response.")

        if not isinstance(suggestions, list):
            raise ValueError("AI provider response does not contain a valid mappings list.")

        targets = (
            {field["name"].strip() for field in target_schema}
            if target_schema is not None else None
        )
        accepted, rejected = [], []
        used_sources, used_targets = set(), set()

        for item in suggestions:
            if not isinstance(item, dict):
                self._reject(rejected, item, "Suggestion was not a valid object.")
                continue

            source, target = item.get("source_column"), item.get("target_field")
            confidence = item.get("confidence")
            reason = item.get("reason", "")

            error = None
            if source not in sources:
                error = "Source column does not exist."
            elif not isinstance(target, str) or not target.strip():
                error = "Target field must be a non-empty string."
            else:
                target = target.strip()
                if targets is not None and target not in targets:
                    error = "Target field does not exist in the supplied schema."
                elif source in used_sources or target in used_targets:
                    error = "Source or target field already mapped."
                elif (
                    isinstance(confidence, bool)
                    or not isinstance(confidence, (int, float))
                    or not 0 <= confidence <= 1
                ):
                    error = "Confidence must be between 0 and 1."

            if error:
                self._reject(rejected, item, error)
                continue

            accepted.append({
                "source_column": source,
                "target_field": target,
                "confidence": round(float(confidence), 3),
                "reason": str(reason),
                "status": "Suggested" if confidence >= 0.85 else "Needs review",
            })
            used_sources.add(source)
            used_targets.add(target)

        unmapped_sources = [s for s in sources if s not in used_sources]
        unmapped_targets = (
            [field["name"].strip() for field in target_schema
             if field["name"].strip() not in used_targets]
            if target_schema is not None else []
        )

        return {
            "mappings": accepted,
            "unmapped_source_columns": unmapped_sources,
            "unmapped_target_fields": unmapped_targets,
            "rejected_suggestions": rejected,
            "summary": {
                "source_column_count": len(sources),
                "target_field_count": len(target_schema) if target_schema is not None else len(accepted),
                "suggested_mapping_count": len(accepted),
                "unmapped_source_count": len(unmapped_sources),
                "unmapped_target_count": len(unmapped_targets),
                "rejected_suggestion_count": len(rejected),
            },
        }

    def apply_manual_mapping(self, dataframe, target_schema, mappings):
        self._validate_target_schema(target_schema)

        if dataframe is None or dataframe.empty:
            raise ValueError("A non-empty source dataset is required.")
        if not isinstance(mappings, list):
            raise ValueError("Mappings must be provided as a list.")

        sources = {str(column) for column in dataframe.columns}
        targets = {field["name"].strip() for field in target_schema}
        validated, used_sources, used_targets = [], set(), set()

        for i, mapping in enumerate(mappings):
            if not isinstance(mapping, dict):
                raise ValueError(f"Mapping {i + 1} must be a dictionary.")

            source, target = mapping.get("source_column"), mapping.get("target_field")

            if source not in sources:
                raise ValueError(f"Unknown source column: {source}")
            if target not in targets:
                raise ValueError(f"Unknown target field: {target}")
            if source in used_sources:
                raise ValueError(f"Source column already mapped: {source}")
            if target in used_targets:
                raise ValueError(f"Target field already mapped: {target}")

            validated.append({
                "source_column": source,
                "target_field": target,
                "confidence": mapping.get("confidence"),
                "reason": mapping.get("reason", "User selected"),
                "status": "Manually mapped",
            })
            used_sources.add(source)
            used_targets.add(target)

        return {
            "mappings": validated,
            "unmapped_source_columns": [
                column for column in dataframe.columns
                if str(column) not in used_sources
            ],
            "unmapped_target_fields": [
                field["name"].strip() for field in target_schema
                if field["name"].strip() not in used_targets
            ],
        }