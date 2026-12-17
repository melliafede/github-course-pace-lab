def pace(km, minutes):
    """Return the pace as m:ss per km."""
    seconds = round(minutes * 60 / km)
    return f"{seconds // 60}:{seconds % 60:02d} /km"

if __name__ == "__main__":
    print(pace(10, 50))
