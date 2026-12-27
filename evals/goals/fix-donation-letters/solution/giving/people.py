import unicodedata


def plain_email(text):
    return text.strip().casefold()


def plain_name(text):
    return " ".join(unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).casefold()).split())


class People:
    def __init__(self, donors):
        self.entries = []
        self.by_email, self.with_address, self.without_address = {}, {}, {}
        for donor in donors:
            self.add(donor)

    def add(self, donor):
        self.entries.append(donor)
        email, name = plain_email(donor["email"]), plain_name(donor["name"])
        if not email:
            self.without_address.setdefault(name, donor)
        else:
            person = self.by_email.setdefault(email, donor)
            named = self.with_address.setdefault(name, [])
            if person not in named:
                named.append(person)

    def find(self, email, name):
        if plain_email(email):
            return self.by_email.get(plain_email(email))
        named = self.with_address.get(plain_name(name), [])
        return named[0] if len(named) == 1 else self.without_address.get(plain_name(name))

    def look_up(self, who):
        named = self.with_address.get(plain_name(who), [None])
        return self.by_email.get(plain_email(who)) or self.find("", who) or named[0]

    def numbers(self):
        return {donor["id"]: self.find(donor["email"], donor["name"])["id"] for donor in self.entries}

    def first_entries(self):
        numbers, first = self.numbers(), {}
        for donor in self.entries:
            first.setdefault(numbers[donor["id"]], donor)
        return first
