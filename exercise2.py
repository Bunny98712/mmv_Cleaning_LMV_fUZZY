# name = input("enter the string")
# n = int(input("enter the number"))
# word = name[n::]
# print(word)

# name = input("enter the name")
# word = name[0::2]
# print(word)

# a = int(input("ente the number"))
# b =int(input("ente the  second number"))
# a,b=b,a
# print("a =",a,
#       "b=",b)

# fruits = ["apple", "banana", "cherry", "date", "elderberry"]
# (fruits.pop(1))
# print(fruits)
# (fruits.append("orange"))
# print(fruits)
# (fruits.insert(2,"orange"))
# print(fruits)

# name = input("entre a sting")
# word = name[::-1]
# print(word)

# sentence = "Learning Python is fun!"
# vow = ["a","e","i","o","u"]
# s = 0
# for i in sentence:
#     if i in vow:
#         s +=1
# print(s)

# ### factorial of the number
# n = int(input("enter the numer:-"))
# s = 1
# for i in range(1,n+1):
#     s =s*i
# print("the factorial of",n,"is",s)

# reverse of  the string
# str = input("enrte the string")
# word = str[::-1]
# print(word)

###maximun and minimum
# nums = input("enr the string")
# print("largestnumber is :-",max(nums))
# print("smallest number is :-",min(nums) )


# list_1 = [int(x) for x in input('Enter your elements sep by space: ').split()]
# print(list_1)

# len = int(input('Enter the length of your list: '))
# list_2 = []
# for i in range(len):
#     nums = int(input(f'Enter your {i+1} elements: '))
#     list_2.append(nums)
# print(list_2)

####---- remove dulicates
# data = [1, 2, 2, 3, 4, 4, 4, 5]
# numbers = set(data)
# l1 = list(numbers)
# print(l1)

# numbers_x = [10, 20, 30, 40, 10]
# if numbers_x[0]==numbers_x[-1]:
#     print("Ture")
# else:
#     print("false")   


# num_list = [10, 20, 33, 46, 55]
# for i in num_list:
#     if i%5==0:
#         print(i)

# for i in range(1,6):
#     for j in range(i):
#         print(i, end=" ")
#     print("\n")     

# n = input("enter the number:-")
# word = n[::-1]
# if n == word:
#     print("number is pallindrome :-",word)
# else:
#     print("number is not pallindrome :-",n)   



list1 = [10, 20, 25, 30, 35]
list2 = [40, 45, 60, 75, 90]
# list3 = []
# for i in list1:
#         if i%2==0:
#             list3.append(i)
# for j in list2:
#       if j%2!=0:
#             list3.append(j)            
# print(list3)

list_3 = [x for x in list1 if x%2!=0] +  [x for x in list2 if x%2==0]
print(list_3)