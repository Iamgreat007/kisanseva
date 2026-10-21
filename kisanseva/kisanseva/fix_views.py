import re

with open('KisanSevaAPP/views.py', 'r') as f:
    c = f.read()

c = c.replace('def home(request):)', 'def home(request):')
c = c.replace("request.session['farmer_id'] = farmer_id)", "request.session['farmer_id'] = farmer_id")
c = c.replace("request.session['agent_ssoid'] = ssoid)", "request.session['agent_ssoid'] = ssoid")
c = c.replace('farmer.save())', 'farmer.save()')
c = c.replace('agent.save())', 'agent.save()')
c = c.replace("del request.session['pending_farmer_id'])", "del request.session['pending_farmer_id']")
c = c.replace("del request.session['pending_agent_ssoid'])", "del request.session['pending_agent_ssoid']")
c = re.sub(r"redirect\(([^)]+)\)\n\s*\)", r"redirect(\1)", c)
c = c.replace("order_by('-date'))", "order_by('-date')")
c = c.replace("order_by('date', 'start_time'))", "order_by('date', 'start_time')")
c = c.replace("request.session['farmer_id']))", "request.session['farmer_id'])")
c = re.sub(r"centers = GSSCenter\.objects\.all\(\)\n\s*\)", "centers = GSSCenter.objects.all()", c)
c = c.replace('Physical stock updated.")))', 'Physical stock updated."))')
c = c.replace('You cannot distribute it from {agent.gss_center.name}.")\n            booking = None)', 'You cannot distribute it from {agent.gss_center.name}."))\n            booking = None')
c = c.replace('Please complete the CAPTCHA.")', 'Please complete the CAPTCHA."))')
c = c.replace('CAPTCHA verification failed. Please try again.")', 'CAPTCHA verification failed. Please try again."))')

with open('KisanSevaAPP/views.py', 'w') as f:
    f.write(c)

print("Fixed views.py")
