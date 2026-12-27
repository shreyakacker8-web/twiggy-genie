
import { useEffect, useState } from "react";
import {
  Search, ShoppingBag, MapPin, Sparkles, Plus,
  Clock, Star, ArrowRight, CheckCircle, X, Send
} from "lucide-react";
import "./App.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function App() {
  const [profile, setProfile] = useState({
    diet: "veg", allergens: [], city: "Delhi", budget: 500
  });
  const [token, setToken] = useState("");
  const [restaurants, setRestaurants] = useState([]);
  const [selected, setSelected] = useState(null);
  const [menu, setMenu] = useState([]);
  const [cart, setCart] = useState(null);
  const [search, setSearch] = useState("");
  const [confirmation, setConfirmation] = useState(null);
  const [order, setOrder] = useState(null);
  const [message, setMessage] = useState("");
  const [chat, setChat] = useState([
    {
      role: "genie",
      text: "Hi! I'm Twiggy Genie ✨ Tell me what you're craving. I'll help you find food that fits your preferences."
    }
  ]);
  const [loading, setLoading] = useState(false);
  const [chatLoading, setChatLoading] = useState(false);
  const [error, setError] = useState("");

  const headers = {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`
  };

  async function request(path, options = {}) {
    const response = await fetch(API + path, {
      ...options,
      headers: { ...headers, ...options.headers }
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Request failed");
    }

    return data;
  }

  async function initialize() {
    setLoading(true);
    setError("");

    try {
      const data = await request("/api/eval/token", {
        method: "POST",
        body: JSON.stringify(profile),
        headers: { "Content-Type": "application/json" }
      });

      setToken(data.token);
      setCart(null);
      setConfirmation(null);
      setOrder(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (token) loadRestaurants();
  }, [token]);

  async function loadRestaurants() {
    try {
      const data = await request(
        `/api/restaurants/search?city=${encodeURIComponent(profile.city)}`
      );

      setRestaurants(
        Array.isArray(data) ? data : data.restaurants || []
      );
    } catch (e) {
      setError(e.message);
    }
  }

  async function openRestaurant(r) {
    setSelected(r);
    setMenu([]);

    try {
      const data = await request(`/api/restaurants/${r.id}/menu`);

      setMenu(
        Array.isArray(data) ? data : data.dishes || data.menu || []
      );
    } catch (e) {
      setError(e.message);
    }
  }

  async function loadCart() {
    try {
      setCart(await request("/api/cart"));
    } catch (e) {
      setError(e.message);
    }
  }

  async function addDish(dish) {
    try {
      await request("/api/cart/items", {
        method: "POST",
        body: JSON.stringify({
          dish_id: dish.id,
          quantity: 1
        })
      });

      await loadCart();
    } catch (e) {
      setError(e.message);
    }
  }

  async function previewOrder() {
    try {
      const result = await request("/api/orders/preview", {
        method: "POST",
        body: JSON.stringify({})
      });

      setConfirmation(result);
    } catch (e) {
      setError(e.message);
    }
  }

  async function placeOrder() {
    try {
      const result = await request("/api/orders/place", {
        method: "POST",
        body: JSON.stringify({
          confirmation_id: confirmation.confirmation_id
        })
      });

      setOrder(result);
      setConfirmation(null);
      setCart(null);
    } catch (e) {
      setError(e.message);
    }
  }

  async function sendMessage() {
    if (!message.trim() || chatLoading) return;

    if (!token) {
      setChat(c => [
        ...c,
        { role: "user", text: message.trim() },
        {
          role: "genie",
          text: "Please apply your food preferences first so I can assist you."
        }
      ]);
      setMessage("");
      return;
    }

    const text = message.trim();

    setChat(c => [...c, { role: "user", text }]);
    setMessage("");
    setChatLoading(true);

    try {
      const result = await request("/api/genie/chat", {
        method: "POST",
        body: JSON.stringify({ message: text })
      });

      setChat(c => [
        ...c,
        {
          role: "genie",
          text: result.reply || "I couldn't generate a response. Please try again."
        }
      ]);
    } catch (e) {
      setChat(c => [
        ...c,
        {
          role: "genie",
          text: `Sorry, I couldn't process that: ${e.message}`
        }
      ]);
    } finally {
      setChatLoading(false);
    }
  }

  const filtered = restaurants.filter(r =>
    `${r.name} ${r.cuisine || ""} ${r.description || ""}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  const cartItems = cart?.items || [];
  const cartTotal = cart?.total ?? cart?.total_amount ?? 0;

  return (
    <div className="app">
      <header className="navbar">
        <div className="brand">
          <span className="brand-icon">✦</span> twiggy<span>genie</span>
        </div>
        <div className="nav-location">
          <MapPin size={16}/> {profile.city}
        </div>
        <div className="nav-right">
          <Sparkles size={17}/> Your food, your way
        </div>
      </header>

      <main className="main">
        <section className="hero">
          <div className="hero-copy">
            <span className="eyebrow">
              <Sparkles size={14}/> YOUR PERSONAL FOOD GENIE
            </span>
            <h1>Cravings meet<br/><span>their match.</span></h1>
            <p>
              Discover delicious food that understands your taste, diet and budget.
            </p>
          </div>
          <div className="hero-art">🍜<span>🥗</span><i>✨</i></div>
        </section>

        <section className="preferences panel">
          <div className="section-heading">
            <div>
              <span className="eyebrow">PERSONALISE YOUR EXPERIENCE</span>
              <h2>Your food preferences</h2>
            </div>
            <button
              className="primary small"
              onClick={initialize}
              disabled={loading}
            >
              {loading ? "Loading..." : "Apply preferences"}
            </button>
          </div>

          <div className="preference-grid">
            <label>Diet
              <select
                value={profile.diet}
                onChange={e => setProfile({...profile, diet:e.target.value})}
              >
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-vegetarian</option>
              </select>
            </label>

            <label>City
              <select
                value={profile.city}
                onChange={e => setProfile({...profile, city:e.target.value})}
              >
                {["Delhi","Mumbai","Bengaluru","Chennai","Hyderabad","Pune"].map(c =>
                  <option key={c}>{c}</option>
                )}
              </select>
            </label>

            <label>Budget (₹)
              <input
                type="number"
                min="1"
                value={profile.budget}
                onChange={e => setProfile({...profile,budget:Number(e.target.value)})}
              />
            </label>

            <label>Allergens
              <select
                multiple
                value={profile.allergens}
                onChange={e => setProfile({
                  ...profile,
                  allergens:Array.from(e.target.selectedOptions,o=>o.value)
                })}
              >
                {["dairy","egg","gluten","peanut","shellfish","soy","tree_nut"].map(a =>
                  <option key={a} value={a}>{a}</option>
                )}
              </select>
            </label>
          </div>

          <p className="hint">
            Hold Ctrl to select multiple allergens. Apply preferences to generate your secure user token.
          </p>
        </section>

        {error && (
          <div className="error">
            <span>{error}</span>
            <button onClick={()=>setError("")}><X size={16}/></button>
          </div>
        )}

        <div className="content-grid">
          <section className="restaurants">
            <div className="section-heading">
              <div>
                <span className="eyebrow">EXPLORE YOUR CITY</span>
                <h2>Find your next favourite</h2>
              </div>
              <span className="count">{filtered.length} places</span>
            </div>

            <div className="searchbar">
              <Search size={19}/>
              <input
                placeholder="Search restaurants or cuisines..."
                value={search}
                onChange={e=>setSearch(e.target.value)}
              />
            </div>

            {!token ? (
              <div className="empty">
                <Sparkles size={32}/>
                <h3>Let's get started!</h3>
                <p>Apply your food preferences to discover restaurants.</p>
              </div>
            ) : (
              <div className="restaurant-list">
                {filtered.map(r => (
                  <button
                    className={`restaurant-card ${selected?.id===r.id?"active":""}`}
                    key={r.id}
                    onClick={()=>openRestaurant(r)}
                  >
                    <div className="restaurant-art">🍽️</div>
                    <div className="restaurant-info">
                      <h3>{r.name}</h3>
                      <p>{r.cuisine}</p>
                      <div className="meta">
                        <span><Star size={13}/> {r.rating || "New"}</span>
                        <span><Clock size={13}/> {r.price_band || "Popular"}</span>
                      </div>
                    </div>
                    <ArrowRight size={18}/>
                  </button>
                ))}
                {!filtered.length && (
                  <div className="empty">No restaurants found. Try another search.</div>
                )}
              </div>
            )}

            {selected && (
              <div className="menu-panel">
                <div className="section-heading">
                  <div>
                    <span className="eyebrow">EXPLORE MENU</span>
                    <h2>{selected.name}</h2>
                  </div>
                  <button className="icon-btn" onClick={()=>setSelected(null)}>
                    <X/>
                  </button>
                </div>

                {menu.map(d => (
                  <div className="dish" key={d.id}>
                    <div>
                      <h3>{d.name}</h3>
                      <p>
                        {d.veg_type} · {d.jain_friendly ? "Jain friendly" : "Regular"} · {d.allergens?.length ? d.allergens.join(", ") : "No listed allergens"}
                      </p>
                      <strong>₹{d.price}</strong>
                    </div>
                    <button className="add-btn" onClick={()=>addDish(d)}>
                      <Plus size={16}/> Add
                    </button>
                  </div>
                ))}
                {!menu.length && <p className="hint">No menu items available.</p>}
              </div>
            )}
          </section>

          <aside className="sidebar">
            <section className="panel cart-panel">
              <div className="section-heading">
                <h2><ShoppingBag size={19}/> Your cart</h2>
                <button className="icon-btn" onClick={loadCart}>↻</button>
              </div>

              {!cart ? (
                <p className="hint">Add dishes to see your cart here.</p>
              ) : (
                <>
                  {cartItems.map((item,i) => (
                    <div className="cart-row" key={item.dish_id||i}>
                      <span>{item.name || item.dish_name} × {item.quantity}</span>
                      <b>₹{item.subtotal ?? item.price}</b>
                    </div>
                  ))}
                  <div className="cart-total">
                    <span>Total</span>
                    <strong>₹{cartTotal}</strong>
                  </div>
                  <button className="primary full" onClick={previewOrder}>
                    Preview order
                  </button>
                </>
              )}
            </section>

            {confirmation && (
              <section className="panel confirm-panel">
                <CheckCircle size={25}/>
                <h3>Review your order</h3>
                <p>Total: ₹{confirmation.total}</p>
                <p>Check everything before placing your order.</p>
                <button className="primary full" onClick={placeOrder}>
                  Confirm & place order
                </button>
                <button className="secondary full" onClick={()=>setConfirmation(null)}>
                  Go back
                </button>
              </section>
            )}

            {order && (
              <section className="panel order-panel">
                <CheckCircle size={25}/>
                <h3>Order placed!</h3>
                <p>Order ID: {order.order_id || order.id || "See backend response"}</p>
                <p>Status: {order.status || order.state || "Placed"}</p>
                <button
                  className="secondary full"
                  onClick={async()=>{
                    try {
                      const x = await request(`/api/orders/${order.order_id || order.id}`);
                      setOrder(x);
                    } catch(e) {
                      setError(e.message);
                    }
                  }}
                >
                  Refresh tracking
                </button>
              </section>
            )}

            <section className="panel genie-panel">
              <div className="genie-title">
                <div className="genie-avatar"><Sparkles/></div>
                <div>
                  <span className="eyebrow">YOUR AI FOOD COMPANION</span>
                  <h2>Ask Twiggy Genie</h2>
                </div>
              </div>

              <div className="chat-messages">
                {chat.map((m,i) => (
                  <div className={`bubble ${m.role}`} key={i}>{m.text}</div>
                ))}
                {chatLoading && (
                  <div className="bubble genie">Twiggy is thinking...</div>
                )}
              </div>

              <form
                className="chat-input"
                onSubmit={e=>{e.preventDefault();sendMessage();}}
              >
                <input
                  value={message}
                  onChange={e=>setMessage(e.target.value)}
                  placeholder="Ask me anything..."
                  disabled={chatLoading}
                />
                <button type="submit" disabled={chatLoading}>
                  <Send size={17}/>
                </button>
              </form>

              <p className="hint">Explore food, preferences and your orders.</p>
            </section>
          </aside>
        </div>

        <footer>✦ Twiggy Genie · Smart food, thoughtful choices.</footer>
      </main>
    </div>
  );
}
