import time

reaction_times = []


def detect_reaction():
    global reaction_times
    start_time = time.time()

    input("Press ENTER when you see an alert!")  # Simulating a reaction to hazard
    reaction_time = time.time() - start_time
    reaction_times.append(reaction_time)

    if len(reaction_times) > 5:
        avg_reaction = sum(reaction_times[-5:]) / 5
        if avg_reaction > 1.5:
            print("⚠️ WARNING: Slow reaction detected. Triggering early alerts!")
        else:
            print("✅ Reaction time is good!")


while True:
    detect_reaction()

