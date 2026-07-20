#------Finding Common Elements---
# list_a = [1, 2, 3, 4, 5]
# list_b = [4, 5, 6, 7, 8]
# set_a = set(list_a)
# set_b = set(list_b)

# common = set_a & set_b
# print(common)



#------- Odd/Even List Splitter------
# numbers = list(map(int, input("Enter the numbers (comma-separated): ").split(",")))
# even = []
# odd = []
# for l1 in numbers:
#     if l1 % 2 == 0:
#         even.append(l1)
#     else:
#         odd.append(l1)
# print("even numbers :-",even)
# print("odd numbers :-",odd)       


#--------Word Length Analysis----
# words = ["apple", "banana", "Cherry", "Date", "Elderberry"]
# for i in words:
#     length = len(i)
#     print(f"{i}-{length}")
#     print(i.capitalize())




import time

count = 5

while count > 0:
    print(count)
    # Pause the program for 1 second
    time.sleep(3)
    # Decrement the counter
    count -= 1

print("Blast off!")



