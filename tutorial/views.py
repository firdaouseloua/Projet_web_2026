from django.shortcuts import render

def tutorial(request):
    return render(request, "tutorial.html")

def step1(request):
    return render(request, "step1.html")

def step2(request):
    return render(request, "step2.html")

def step3(request):
    return render(request, "step3.html")

def step4(request):
    return render(request, "step4.html")

def step5(request):
    return render(request, "step5.html")        