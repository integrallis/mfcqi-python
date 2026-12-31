class Rules:
    def rule0(self, a, b, c):
        r = 0
        for i in range(a):
            if i > b and i < c:
                while r < c:
                    if r == 0 or r == a:
                        r += 2
                    else:
                        r += 1
            elif i == b:
                r -= 1
        return r
    def rule1(self, a, b, c):
        r = 0
        for i in range(a):
            if i > b and i < c:
                while r < c:
                    if r == 1 or r == a:
                        r += 2
                    else:
                        r += 1
            elif i == b:
                r -= 1
        return r
    def rule2(self, a, b, c):
        r = 0
        for i in range(a):
            if i > b and i < c:
                while r < c:
                    if r == 2 or r == a:
                        r += 2
                    else:
                        r += 1
            elif i == b:
                r -= 1
        return r
    def rule3(self, a, b, c):
        r = 0
        for i in range(a):
            if i > b and i < c:
                while r < c:
                    if r == 3 or r == a:
                        r += 2
                    else:
                        r += 1
            elif i == b:
                r -= 1
        return r
    def rule4(self, a, b, c):
        r = 0
        for i in range(a):
            if i > b and i < c:
                while r < c:
                    if r == 4 or r == a:
                        r += 2
                    else:
                        r += 1
            elif i == b:
                r -= 1
        return r
    def rule5(self, a, b, c):
        r = 0
        for i in range(a):
            if i > b and i < c:
                while r < c:
                    if r == 5 or r == a:
                        r += 2
                    else:
                        r += 1
            elif i == b:
                r -= 1
        return r
