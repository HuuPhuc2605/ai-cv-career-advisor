from urllib.parse import unquote, urlparse

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_workflow_broker_settings_preserve_credentials_and_virtual_host():
    settings = Settings(_env_file=None, spring_rabbitmq_host="broker.example",
                        spring_rabbitmq_username="user@team",
                        spring_rabbitmq_password="p:/?#%word",
                        spring_rabbitmq_ssl_enabled=True)
    parsed = urlparse(settings.rabbitmq_url)
    assert parsed.scheme == "amqps"
    assert parsed.port == 5671
    assert unquote(parsed.username) == "user@team"
    assert unquote(parsed.password) == "p:/?#%word"
    assert unquote(parsed.path[1:]) == "/"


def test_explicit_broker_url_takes_precedence():
    settings = Settings(_env_file=None, rabbitmq_url="amqp://localhost:5672//",
                        spring_rabbitmq_host="unused.example")
    assert settings.rabbitmq_url == "amqp://localhost:5672//"


def test_split_broker_settings_require_credentials():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, spring_rabbitmq_host="broker.example")


def test_settings_validation_and_repr_do_not_expose_backend_secrets():
    secret="private-test-credential"
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, spring_rabbitmq_host="broker.example", supabase_secret_key=secret)
    assert secret not in str(error.value)
    settings=Settings(_env_file=None, supabase_secret_key=secret, internal_api_token=secret,
                      llm_api_key=secret, s3_secret_key=secret)
    assert secret not in repr(settings)


def test_split_broker_settings_reject_url_as_hostname():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, spring_rabbitmq_host="https://broker.example",
                 spring_rabbitmq_username="user", spring_rabbitmq_password="password")
