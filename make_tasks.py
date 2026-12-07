import json
O={"A101":"shipped","A102":"pending","A103":"cancelled","A104":"delivered"}
P={"laptop":55000,"mouse":700,"monitor":12000,"keyboard":1500}
T=[]
def add(q,exp,tools,inputs): T.append({"id":len(T)+1,"question":q,"expected":str(exp),"tools":tools,"mock_inputs":inputs})
for k,v in O.items(): add(f"What is the status of order {k}? Answer with one word.",v,["order_status"],[k])
for k,v in P.items(): add(f"What is the price of a {k}? Answer with the number only.",v,["price"],[k])
for a,b in [(37,48),(125,64),(999,12),(2048,16)]: add(f"Use the calculator: {a} * {b}. Number only.",a*b,["calculator"],[f"{a}*{b}"])
for item,q in [("laptop",3),("mouse",12),("monitor",4),("keyboard",7)]:
    add(f"What do {q} units of {item} cost? Number only.",P[item]*q,["price","calculator"],[item,f"{P[item]}*{q}"])
for a,b in [("laptop","mouse"),("monitor","keyboard"),("laptop","monitor"),("keyboard","mouse")]:
    add(f"How much more does a {a} cost than a {b}? Number only.",P[a]-P[b],["price","price","calculator"],[a,b,f"{P[a]}-{P[b]}"])
json.dump(T,open("tasks.json","w"),indent=1)
