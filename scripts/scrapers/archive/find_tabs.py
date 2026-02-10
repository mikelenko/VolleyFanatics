filename = 'VolleyStationWidget.html'
with open(filename, 'r', encoding='utf-8') as f:
    content = f.read()

index = content.find('class="set-tabs"')
if index != -1:
    start = max(0, index - 500)
    end = min(len(content), index + 1000)
    print(content[start:end])
else:
    print("Not found")
