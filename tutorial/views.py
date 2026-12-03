from pathlib import Path
from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import render

EXAMPLES_DIR = Path(settings.BASE_DIR) / "data" / "examples" / "tutorial"

def list_examples():
    if not EXAMPLES_DIR.is_dir():
        return []
    return sorted(f.name for f in EXAMPLES_DIR.iterdir() if f.is_file())

def tutorial(request):
    return render(request, "tutorial.html")

def step1(request):
    return render(request, "step1.html")

def step2(request):
    return render(request, "step2.html")

def step3(request):
    return render(request, "step3.html", {"files": list_examples()})

def step4(request):
    return render(request, "step4.html")

def step5(request):
    return render(request, "step5.html")        

def download_example(request, filename):
    if filename not in list_examples():
        raise Http404("File not found")
    return FileResponse(
        open(EXAMPLES_DIR / filename, "rb"),
        filename=filename,
    )    