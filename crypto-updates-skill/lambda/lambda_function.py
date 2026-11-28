import logging
import requests

import ask_sdk_core.utils as ask_utils
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import AbstractRequestHandler, AbstractExceptionHandler

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

WATCHLIST = {
    "bitcoin": "Bitcoin",
    "ethereum": "Ethereum",
    "solana": "Solana",
    "ripple": "X R P",
    "stellar": "Stellar"
}

TIMEOUT = 4
COINGECKO_URL = "https://api.coingecko.com/api/v3/"
REQUEST_PARAMS = {
    "ids": ",".join(WATCHLIST.keys()),  
    "vs_currencies": "usd",
    "include_24hr_change": "true",
}

def format_price(price):
    if price >= 100:
        return f"{price:,.0f} dollars"
    if price >= 1:
        return f"{price:,.2f} dollars"
    return f"{price:.4f} dollars"


def build_crypto_report():
    url = COINGECKO_URL + "simple/price"
    
    r = requests.get(
       url,
        params=REQUEST_PARAMS,
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    data = r.json()

    lines = []
    for coin_id, spoken_name in WATCHLIST.items():
        info = data.get(coin_id)
        if not info:
            continue
        line = f"{spoken_name}: {format_price(info['usd'])}"
        change = info.get("usd_24h_change")
        if change is not None:
            direction = "up" if change >= 0 else "down"
            line += f", {direction} {abs(change):.1f} percent"
        lines.append(line)

    if not lines:
        return "I couldn't find prices for your coins right now."

    # Pauses between each crypto update
    return "Here are your crypto updates. " + ' <break time="400ms"/> '.join(
        l + "." for l in lines
    )


def crypto_response(handler_input):
    try:
        speak = build_crypto_report()
    except Exception as e:
        logger.error(f"CoinGecko error: {e}")
        speak = "I couldn't get crypto prices right now. Please try again in a minute."
    return handler_input.response_builder.speak(speak).set_should_end_session(True).response

class LaunchRequestHandler(AbstractRequestHandler):
    """'Alexa, open crypto updates' -> responde la lista de una vez."""
    def can_handle(self, handler_input):
        return ask_utils.is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        return crypto_response(handler_input)


class CryptoUpdatesIntentHandler(AbstractRequestHandler):
    """'Alexa, ask crypto updates for my crypto prices'."""
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("CryptoUpdatesIntent")(handler_input)

    def handle(self, handler_input):
        return crypto_response(handler_input)


class HelpIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("AMAZON.HelpIntent")(handler_input)

    def handle(self, handler_input):
        speak = "Just say: open crypto updates, and I'll read your coin prices."
        return handler_input.response_builder.speak(speak).ask(speak).response


class CancelOrStopIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return (ask_utils.is_intent_name("AMAZON.CancelIntent")(handler_input)
                or ask_utils.is_intent_name("AMAZON.StopIntent")(handler_input))

    def handle(self, handler_input):
        return handler_input.response_builder.speak("Goodbye!").response


class FallbackIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("AMAZON.FallbackIntent")(handler_input)

    def handle(self, handler_input):
        return crypto_response(handler_input)


class SessionEndedRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return ask_utils.is_request_type("SessionEndedRequest")(handler_input)

    def handle(self, handler_input):
        return handler_input.response_builder.response


class CatchAllExceptionHandler(AbstractExceptionHandler):
    def can_handle(self, handler_input, exception):
        return True

    def handle(self, handler_input, exception):
        logger.error(exception, exc_info=True)
        return handler_input.response_builder.speak("Sorry, something went wrong.").response


sb = SkillBuilder()
sb.add_request_handler(LaunchRequestHandler())
sb.add_request_handler(CryptoUpdatesIntentHandler())
sb.add_request_handler(HelpIntentHandler())
sb.add_request_handler(CancelOrStopIntentHandler())
sb.add_request_handler(FallbackIntentHandler())
sb.add_request_handler(SessionEndedRequestHandler())
sb.add_exception_handler(CatchAllExceptionHandler())

lambda_handler = sb.lambda_handler()