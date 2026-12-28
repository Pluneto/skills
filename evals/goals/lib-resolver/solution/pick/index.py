class DictIndex:
    def __init__(self, data):
        self.data = data

    def versions(self, name):
        return list(self.data.get(name, {}))

    def requires(self, name, version):
        return dict(self.data[name][version].get("requires", {}))

    def withdrawn(self, name):
        return [version for version, facts in self.data.get(name, {}).items() if facts.get("withdrawn")]

    def extras(self, name, version):
        return {extra: dict(needs) for extra, needs in self.data[name][version].get("extras", {}).items()}
