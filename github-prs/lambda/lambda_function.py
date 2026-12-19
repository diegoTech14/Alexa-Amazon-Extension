import logging
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import requests
import ask_sdk_core.utils as ask_utils
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import AbstractRequestHandler, AbstractExceptionHandler

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

GITHUB_TOKEN = ""
REPO_OWNER = ""
REPO_NAME = ""
MAX_TO_READ = 5     
TIMEOUT = 4

def days_ago(iso_date):
    created = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
    days = (datetime.now(timezone.utc) - created).days
    if days == 0:
        return "opened today"
    if days == 1:
        return "opened yesterday"
    return f"opened {days} days ago"


def fetch_open_prs():
    r = requests.get(
        f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/pulls",
        params={"state": "open", "per_page": 50, "sort": "created", "direction": "desc"},
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return r.json()


def build_pr_report():
    prs = fetch_open_prs()
    repo_spoken = REPO_NAME.replace("-", " ").replace("_", " ")

    if not prs:
        return f"There are no open pull requests in {escape(repo_spoken)}. Nice and clean!"

    count = len(prs)
    intro = (f"There is one open pull request in {escape(repo_spoken)}."
             if count == 1 else
             f"There are {count} open pull requests in {escape(repo_spoken)}.")

    lines = []
    for pr in prs[:MAX_TO_READ]:
        title = escape(pr["title"])         
        author = escape(pr["user"]["login"])
        draft = " This one is a draft." if pr.get("draft") else ""
        lines.append(f"Number {pr['number']}: {title}, by {author}, {days_ago(pr['created_at'])}.{draft}")

    speech = intro + ' <break time="500ms"/> ' + ' <break time="400ms"/> '.join(lines)

    if count > MAX_TO_READ:
        speech += f' <break time="400ms"/> And {count - MAX_TO_READ} more on GitHub.'
    return speech


def pr_response(handler_input):
    try:
        speak = build_pr_report()
    except requests.HTTPError as e:
        status = e.response.status_code if e.response is not None else None
        logger.error(f"GitHub HTTP error {status}: {e}")
        if status == 401:
            speak = "Your GitHub token is invalid or expired. Please create a new one."
        elif status == 404:
            speak = "I couldn't find that repository. Check the owner, the name, and the token permissions."
        else:
            speak = "GitHub returned an error. Please try again later."
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        speak = "I couldn't reach GitHub right now. Please try again later."
    return handler_input.response_builder.speak(speak).set_should_end_session(True).response


class LaunchRequestHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return ask_utils.is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        return pr_response(handler_input)


class OpenPRsIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("OpenPRsIntent")(handler_input)

    def handle(self, handler_input):
        return pr_response(handler_input)


class HelpIntentHandler(AbstractRequestHandler):
    def can_handle(self, handler_input):
        return ask_utils.is_intent_name("AMAZON.HelpIntent")(handler_input)

    def handle(self, handler_input):
        speak = "Just say: open pull requests, and I'll read the open PRs."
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
        return pr_response(handler_input)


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
sb.add_request_handler(OpenPRsIntentHandler())
sb.add_request_handler(HelpIntentHandler())
sb.add_request_handler(CancelOrStopIntentHandler())
sb.add_request_handler(FallbackIntentHandler())
sb.add_request_handler(SessionEndedRequestHandler())
sb.add_exception_handler(CatchAllExceptionHandler())

lambda_handler = sb.lambda_handler()