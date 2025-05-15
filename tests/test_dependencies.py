# import pytest
# from fastapi import HTTPException
#
# from app.users.dependencies import SortQueryParams
#
#
# @pytest.mark.parametrize("sort_value", ["created_at:desc", "username:asc", "is_active:desc"])
# def test_valid_sort_params(sort_value):
#     """Test valid sort parameter formats are accepted."""
#     params = SortQueryParams(sort=sort_value)
#     assert params.sort == sort_value
#
#
# def test_default_sort_param():
#     """Test default sort parameter is 'created_at:desc'."""
#     params = SortQueryParams()
#     assert params.sort == "created_at:desc"
#
#
# @pytest.mark.parametrize("invalid_sort", ["invalid", "field", "field:asc:desc", "::"])
# def test_invalid_format_raises_error(invalid_sort):
#     """Test invalid sort formats trigger HTTP 400 errors."""
#     with pytest.raises(HTTPException) as exc_info:
#         SortQueryParams(sort=invalid_sort)
#     assert exc_info.value.status_code == 400
#     assert "Invalid sort format" in exc_info.value.detail
#
#
# @pytest.mark.parametrize("invalid_field", ["email", "id", "nonexistent"])
# def test_invalid_field_raises_error(invalid_field):
#     """Test invalid sort fields list allowed options in error message."""
#     with pytest.raises(HTTPException) as exc_info:
#         SortQueryParams(sort=f"{invalid_field}:asc")
#
#     allowed_fields = {"created_at", "username", "is_active", "is_superuser"}
#     for field in allowed_fields:
#         assert field in exc_info.value.detail
#
#
# @pytest.mark.parametrize("invalid_direction", ["ascend", "descend", "up"])
# def test_invalid_direction_raises_error(invalid_direction):
#     """Test invalid sort directions show allowed options."""
#     with pytest.raises(HTTPException) as exc_info:
#         SortQueryParams(sort=f"username:{invalid_direction}")
#     assert "asc" in exc_info.value.detail
#     assert "desc" in exc_info.value.detail
#
#
# @pytest.mark.parametrize("direction", ["ASC", "DESC", "AsC"])
# def test_case_sensitive_direction(direction):
#     """Test direction case sensitivity (lowercase required)."""
#     with pytest.raises(HTTPException) as exc_info:
#         SortQueryParams(sort=f"username:{direction}")
#     assert "asc" in exc_info.value.detail
#     assert "desc" in exc_info.value.detail
#
#
# @pytest.mark.parametrize("field", SortQueryParams.ALLOWED_SORT_FIELDS)
# @pytest.mark.parametrize("direction", SortQueryParams.ALLOWED_DIRECTIONS)
# def test_all_valid_combinations(field, direction):
#     """Test all valid field-direction combinations are accepted."""
#     sort_str = f"{field}:{direction}"
#     params = SortQueryParams(sort=sort_str)
#     assert params.sort == sort_str
