def recommend_bikes(bikes):
    def score(bike):
        price_score = max(0, 1 - (bike['price'] / 300000))  # lower price = higher score
        mileage_score = bike['mileage'] / 100               # higher mileage = higher score
        return (price_score * 0.5) + (mileage_score * 0.5)  # equal weight for price & mileage

    sorted_bikes = sorted(bikes, key=score, reverse=True)
    return sorted_bikes
