.PHONY: demo test tune
demo:   ; python3 -m nearmiss.run_demo
test:   ; python3 -m unittest discover -s tests -v
tune:   ; python3 -m nearmiss.tune
