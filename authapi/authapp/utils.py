from rest_framework.response import Response
from rest_framework import status as http_status

def build_response(
    message="No message found",
    status=False,
    status_code=500,
    response=None,
    http_status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR
):
    return Response({
        "message": message,
        "status": status,
        "status_code": status_code,
        "response": response
    }, status=http_status_code)