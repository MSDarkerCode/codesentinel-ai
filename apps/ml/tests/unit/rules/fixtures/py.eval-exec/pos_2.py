def run_snippet(request):
    code = request.get("code")
    exec(code)
