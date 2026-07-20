## star Pattern ####
# c = int(input("input the number:-"))
# for i in range(c,0,-1):
#     for j in range (0,i):
#         print("*", end=" ")
#     print("\n")      

num = int(input("enter the number:-"))

a, b = 0, 1

for i in range(1, (num + 1)):
    for j in range(0, i):
        print(a, end=" ")  
        a, b = b, a + b    
print()  
