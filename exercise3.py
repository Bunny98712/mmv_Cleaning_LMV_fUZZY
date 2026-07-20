# income = int(input("enter the income value :-"))
# tax = 0
# if (income <= 10000):
#     print("0 % tax ") 
# elif(income >= 10000):
#     tax = (income-10000)*10/100
#     print(tax)      

# number = int(input("enter the range"))
# for i in range(1,number+1):
#     for j in range(1,11):
#         print(i*j, end="\t") 
#     print("\n")    

#  single number table
# number = int(input("enter the range"))
# for i in range(1,11):
#     print(i*number,end="\t")


###-pallindrome##
number = input("enter the number:-")
pd = number[::-1]
if (number == pd):
    print("the number is pallindrome")
else:
    print("Number is not pallindrome")