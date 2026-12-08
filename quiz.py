import random
QUESTIONS = [
 ("Choose the correct sentence:", ["She go to school.", "She goes to school.", "She going school."], 1, "With he/she/it in present simple, use goes."),
 ("Past form of write?", ["writed", "written", "wrote"], 2, "Write – wrote – written."),
 ("___ honest man", ["a", "an", "the"], 1, "Honest begins with a vowel sound because h is silent."),
 ("Interested ___ music", ["on", "in", "at"], 1, "The correct phrase is interested in."),
 ("Opposite of ancient?", ["modern", "old", "historic"], 0, "Modern means contemporary; ancient means very old.")
]
def make_question():
    return random.choice(QUESTIONS)
