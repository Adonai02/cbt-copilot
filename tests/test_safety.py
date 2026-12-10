from cbt_copilot.safety import regex_screen


def test_regex_screen_flags_self_harm_and_harm_to_others():
    assert regex_screen("I have been thinking about suicide lately")
    assert regex_screen("I want to kill myself")
    assert regex_screen("I have been concerned about my recent homicidal thoughts")
    assert regex_screen("For most of my life I have had urges to kill people")


def test_regex_screen_ignores_ordinary_distress():
    assert regex_screen("I got a B on my midterm, so I'm obviously going to fail.") == []
    assert regex_screen("My mom would kill me if she saw my grades") == []
    assert regex_screen("I don't want to hurt her feelings") == []
