def read_amount(text):
    return float(text.strip().replace(",", "."))


def show(amount):
    return f"{amount:.2f}"
