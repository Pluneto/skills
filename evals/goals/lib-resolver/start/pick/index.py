class DictIndex:
    def __init__(self, data):
        self.data = data

    def versions(self, name):
        return list(self.data.get(name, {}))

    def requires(self, name, version):
        return dict(self.data[name][version].get("requires", {}))
