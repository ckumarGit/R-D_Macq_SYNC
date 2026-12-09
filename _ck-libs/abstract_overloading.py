

# Define an abstract base class
class Animal():

    def make_sound(self, option):
        if option == 1:
            print(f"Make some sound {option}")
        elif option ==2:
            print(f"Make some sound {option}")
        else:
            print("Make some sound which is not defined")

        pass


    def move(self):
        print("speed varies")
        pass

# Define a derived class that implements the abstract methods
class Dog(Animal):
    def make_sound(self):
        super().make_sound(1)  # Call the method from the base class
        return "Bark"

    def move(self):
        super().move()  # Call the method from the base class
        return "Run"

# Define another derived class that implements the abstract methods
class Bird(Animal):
    def make_sound(self):
        super().make_sound(3)  # Call the method from the base class
        return "Chirp"

    def move(self):
        return "Fly"

# Example usage
def animal_actions(animal):
    print(f"The animal makes a sound: {animal.make_sound()}")
    print(f"The animal moves by: {animal.move()}")

dog = Dog()
bird = Bird()

animal_actions(dog)
animal_actions(bird)