A =int(input("ENTER A NUMBER:- "))
b = int(input("enter a another nummber:-"))
c = str(input("enter a operator:- eg +,-,//"))
if c == "+":
    print("the sum of  " + str(A) + " and " + str(b) + " is :-", A + b)
elif c == "-":
    print("the difference of  " + str(A) + " and " + str(b) + " is :-", A - b)   
elif c == "*":
    print("the product of  " + str(A) + " and " + str(b) + " is :-", A * b)
elif c == "/":
    print("the quotient of  " + str(A) + " and " + str(b) + " is :-", A / b)
elif c == "//":
    print("the remainder of  " + str(A) + " and " + str(b) + " is :-", A // b)
elif c=="**":
    print("the square of  " + str(A) + " and " + str(b) + " is :-", A ** b)
else:
    print("Invalid operator")
print("thank you for using this calculator")    

    